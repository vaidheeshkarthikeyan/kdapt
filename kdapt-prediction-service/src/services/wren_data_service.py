"""
WrenAI Data Service Integration
Provides direct access to WrenAI infrastructure for retrieving actual tabular data
"""

import json
import base64
import asyncio
import aiohttp
import pandas as pd
from typing import Dict, List, Any, Optional, Tuple
from ..logger import logger


class WrenDataService:
    """Service for retrieving actual data from WrenAI infrastructure"""

    def __init__(self):
        # WrenAI service endpoints (external container names since we're in different compose context)
        self.wren_engine_url = "http://wrenai-wren-engine-1:8080"
        self.wren_ibis_url = "http://wrenai-ibis-server-1:8000"
        self.wren_ai_url = "http://wrenai-wren-ai-service-1:5555"

        # Default connection configuration for WrenAI cache database
        self.default_connection_info = {
            "host": "wrenai-cache-1",
            "port": "5432",
            "user": "wrenai",
            "password": "wrenai",
            "database": "wrenai"
        }

    async def get_mdl_manifest(self) -> Dict[str, Any]:
        """
        Get the current MDL manifest from WrenAI system
        This defines the data model schema for query execution
        """
        try:
            async with aiohttp.ClientSession() as session:
                # Try to get manifest from semantics endpoint
                async with session.get(f"{self.wren_ai_url}/v1/semantics") as response:
                    if response.status == 200:
                        data = await response.json()
                        logger.info("Retrieved MDL manifest from WrenAI semantics")
                        return data

                # Fallback: construct basic manifest for hotel data
                logger.warning("Could not get MDL manifest, using fallback")
                return self._get_fallback_manifest()

        except Exception as e:
            logger.error(f"Error getting MDL manifest: {e}")
            return self._get_fallback_manifest()

    def _get_fallback_manifest(self) -> Dict[str, Any]:
        """Fallback MDL manifest matching Wren-UI pattern"""
        return {
            "catalog": "wrenai",
            "schema": "public",
            "models": [
                {
                    "name": "public_hotel_occupancy",
                    "refSql": "SELECT * FROM public_hotel_occupancy",
                    "columns": [
                        {"name": "occupancy_date", "type": "date"},
                        {"name": "avg_room_rate", "type": "double"},
                        {"name": "total_revenue", "type": "double"},
                        {"name": "rooms_available", "type": "integer"},
                        {"name": "rooms_occupied", "type": "integer"},
                        {"name": "occupancy_rate", "type": "double"}
                    ]
                }
            ]
        }

    async def execute_sql_via_ibis(
        self,
        sql: str,
        limit: int = 500,
        datasource: str = "postgres"
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Execute SQL query via WrenAI Ibis server and get actual tabular data

        Args:
            sql: SQL query to execute
            limit: Maximum number of rows to return
            datasource: Database type (postgres, duckdb, etc.)

        Returns:
            (success, data) where data contains columns and rows
        """
        try:
            manifest = await self.get_mdl_manifest()
            manifest_b64 = base64.b64encode(json.dumps(manifest).encode()).decode()

            payload = {
                "sql": sql,
                "manifestStr": manifest_b64,
                "connectionInfo": self.default_connection_info
            }

            url = f"{self.wren_ibis_url}/v3/connector/{datasource}/query"
            if limit:
                url += f"?limit={limit}"

            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload) as response:
                    if response.status == 200:
                        data = await response.json()
                        logger.info(f"Successfully executed SQL via Ibis: {len(data.get('data', []))} rows")
                        return True, data
                    else:
                        error_text = await response.text()
                        logger.error(f"Ibis query failed: {response.status} - {error_text}")
                        return False, {"error": f"Query failed: {response.status}"}

        except Exception as e:
            logger.error(f"Error executing SQL via Ibis: {e}")
            return False, {"error": str(e)}

    async def execute_sql_via_engine(
        self,
        sql: str,
        limit: int = 500
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Execute SQL query via WrenAI Engine (DuckDB) and get actual tabular data

        Args:
            sql: SQL query to execute
            limit: Maximum number of rows to return

        Returns:
            (success, data) where data contains columns and rows
        """
        try:
            manifest = await self.get_mdl_manifest()

            payload = {
                "sql": sql,
                "manifest": manifest,
                "limit": limit
            }

            url = f"{self.wren_engine_url}/v1/mdl/preview"

            async with aiohttp.ClientSession() as session:
                async with session.get(url, json=payload) as response:
                    if response.status == 200:
                        data = await response.json()
                        logger.info(f"Successfully executed SQL via Engine: {len(data.get('data', []))} rows")
                        return True, data
                    else:
                        error_text = await response.text()
                        logger.error(f"Engine query failed: {response.status} - {error_text}")
                        return False, {"error": f"Query failed: {response.status}"}

        except Exception as e:
            logger.error(f"Error executing SQL via Engine: {e}")
            return False, {"error": str(e)}

    async def get_question_data(self, question_id: int) -> Tuple[bool, Dict[str, Any]]:
        """
        Get actual tabular data for a specific question by re-executing its SQL

        Args:
            question_id: ID of the question to get data for

        Returns:
            (success, data) with actual tabular data ready for prediction analysis
        """
        try:
            # First get the original question and its SQL
            from .database import wren_db_manager

            query = """
            SELECT id, question, sql, status
            FROM question
            WHERE id = %s
            """
            df = await wren_db_manager.fetch_data(query, params=(question_id,))

            if df.empty:
                return False, {"error": "Question not found"}

            sql = df.iloc[0]['sql']
            if not sql:
                return False, {"error": "No SQL found for question"}

            logger.info(f"Re-executing SQL for question {question_id}: {sql[:100]}...")

            # Try Ibis first (more robust for production data)
            success, data = await self.execute_sql_via_ibis(sql, limit=500)

            if not success:
                # Fallback to Engine
                logger.info("Ibis failed, trying Engine...")
                success, data = await self.execute_sql_via_engine(sql, limit=500)

            if success:
                # Convert to standardized format for prediction analysis
                return True, {
                    "question_id": question_id,
                    "sql": sql,
                    "columns": data.get("columns", []),
                    "data": data.get("data", []),
                    "row_count": len(data.get("data", [])),
                    "status": "success"
                }
            else:
                return False, data

        except Exception as e:
            logger.error(f"Error getting question data: {e}")
            return False, {"error": str(e)}

    async def get_hotel_occupancy_for_prediction(self) -> Tuple[bool, pd.DataFrame]:
        """
        Get hotel occupancy data specifically formatted for prediction analysis
        Using exact SQL pattern that works in Wren-UI

        Returns:
            (success, dataframe) with hotel data ready for time series prediction
        """
        try:
            # Exact SQL that works in Wren-UI logs
            sql = '''SELECT "occupancy_date", "avg_room_rate", "total_revenue", CASE WHEN EXTRACT(DOW FROM CAST("occupancy_date" AS TIMESTAMP)) IN (0, 6) THEN 'Weekend' ELSE 'Weekday' END AS "weekend_pattern", EXTRACT(MONTH FROM CAST("occupancy_date" AS TIMESTAMP)) AS "month_of_year" FROM "public_hotel_occupancy" WHERE "occupancy_date" >= CURRENT_DATE - INTERVAL '3' YEARS ORDER BY "occupancy_date"'''

            success, data = await self.execute_sql_via_ibis(sql, limit=500)

            if success and data.get("data"):
                # Convert to pandas DataFrame for prediction analysis
                df = pd.DataFrame(data["data"], columns=data["columns"])

                # Ensure proper data types for prediction
                if 'date' in df.columns:
                    df['date'] = pd.to_datetime(df['date'])

                numeric_columns = ['avg_room_rate', 'total_revenue', 'month_of_year']
                for col in numeric_columns:
                    if col in df.columns:
                        df[col] = pd.to_numeric(df[col], errors='coerce')

                logger.info(f"Hotel data ready for prediction: {len(df)} rows, {list(df.columns)}")
                return True, df
            else:
                logger.error(f"Failed to get hotel data: {data}")
                return False, pd.DataFrame()

        except Exception as e:
            logger.error(f"Error getting hotel data for prediction: {e}")
            return False, pd.DataFrame()


# Global instance
wren_data_service = WrenDataService()