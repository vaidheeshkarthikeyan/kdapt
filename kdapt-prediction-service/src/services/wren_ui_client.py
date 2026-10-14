"""
WrenUI GraphQL Client - Abstraction layer for client data access
Uses Wren-UI's GraphQL API to execute SQL without direct database access
"""

import asyncio
import aiohttp
import pandas as pd
import os
from typing import Dict, List, Any, Optional, Tuple
from ..logger import logger


class WrenUIClient:
    """Client for accessing data through WrenUI GraphQL API"""

    def __init__(self):
        # WrenUI GraphQL endpoint
        self.wren_ui_url = os.getenv("WREN_UI_GRAPHQL_URL", "http://wren-ui:3000/api/graphql")
        # For external access: "http://localhost:3004/api/graphql"

    async def execute_sql(
        self,
        sql: str,
        limit: int = 10000,  # Increased default for prediction datasets
        project_id: Optional[str] = None
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Execute SQL query through WrenUI GraphQL API

        Args:
            sql: SQL query to execute
            limit: Maximum number of rows to return
            project_id: Optional project ID for multi-tenant scenarios

        Returns:
            (success, data) where data contains columns and rows
        """
        try:
            # GraphQL mutation for SQL execution
            mutation = """
            mutation($sql: String!, $limit: Int, $projectId: String) {
                previewSql(data: {
                    sql: $sql,
                    limit: $limit,
                    projectId: $projectId
                })
            }
            """

            variables = {
                "sql": sql,
                "limit": limit
            }
            if project_id:
                variables["projectId"] = project_id

            payload = {
                "query": mutation,
                "variables": variables
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.wren_ui_url,
                    json=payload,
                    headers={"Content-Type": "application/json"}
                ) as response:
                    if response.status == 200:
                        result = await response.json()

                        if "errors" in result:
                            logger.error(f"GraphQL errors: {result['errors']}")
                            return False, {"error": f"GraphQL errors: {result['errors']}"}

                        data = result["data"]["previewSql"]

                        # Convert to standardized format
                        standardized_data = {
                            "columns": [col["name"] for col in data["columns"]],
                            "data": data["data"],
                            "row_count": len(data["data"]),
                            "column_metadata": data["columns"],
                            "correlation_id": data.get("correlationId"),
                            "cache_hit": data.get("cacheHit", False)
                        }

                        logger.info(f"Successfully executed SQL via WrenUI: {len(data['data'])} rows")
                        return True, standardized_data
                    else:
                        error_text = await response.text()
                        logger.error(f"WrenUI GraphQL failed: {response.status} - {error_text}")
                        return False, {"error": f"Request failed: {response.status}"}

        except Exception as e:
            logger.error(f"Error executing SQL via WrenUI: {e}")
            return False, {"error": str(e)}

    async def execute_sql_chunked(
        self,
        sql: str,
        chunk_size: int = 10000,
        max_rows: Optional[int] = None,
        project_id: Optional[str] = None
    ) -> Tuple[bool, pd.DataFrame]:
        """
        Execute large SQL queries in chunks to handle massive datasets

        Args:
            sql: SQL query (should include ORDER BY for consistent chunking)
            chunk_size: Number of rows per chunk
            max_rows: Maximum total rows to retrieve (None = no limit)
            project_id: Optional project ID

        Returns:
            (success, dataframe) with complete dataset
        """
        try:
            logger.info(f"Executing chunked SQL query with chunk_size={chunk_size}")

            all_data = []
            columns = None
            offset = 0
            total_retrieved = 0

            while True:
                # Add LIMIT and OFFSET to the SQL
                chunked_sql = f"{sql} LIMIT {chunk_size} OFFSET {offset}"

                success, chunk_data = await self.execute_sql(
                    chunked_sql,
                    limit=chunk_size,
                    project_id=project_id
                )

                if not success:
                    logger.error(f"Failed to get chunk at offset {offset}")
                    return False, pd.DataFrame()

                if not chunk_data.get("data"):
                    # No more data
                    break

                if columns is None:
                    columns = chunk_data["columns"]

                all_data.extend(chunk_data["data"])
                total_retrieved += len(chunk_data["data"])
                offset += chunk_size

                logger.info(f"Retrieved chunk: {len(chunk_data['data'])} rows (total: {total_retrieved})")

                # Check if we've hit the max_rows limit
                if max_rows and total_retrieved >= max_rows:
                    all_data = all_data[:max_rows]
                    logger.info(f"Hit max_rows limit: {max_rows}")
                    break

                # If we got fewer rows than chunk_size, we're done
                if len(chunk_data["data"]) < chunk_size:
                    break

            # Convert to DataFrame
            if all_data and columns:
                df = pd.DataFrame(all_data, columns=columns)
                logger.info(f"Chunked query complete: {len(df)} total rows retrieved")
                return True, df
            else:
                logger.warning("No data retrieved from chunked query")
                return True, pd.DataFrame()

        except Exception as e:
            logger.error(f"Error in chunked SQL execution: {e}")
            return False, pd.DataFrame()

    async def get_question_data(self, question_id: int, sql: str) -> Tuple[bool, Dict[str, Any]]:
        """
        Get actual tabular data for a specific question by executing its SQL

        Args:
            question_id: ID of the question
            sql: SQL query from the question

        Returns:
            (success, data) with actual tabular data ready for prediction analysis
        """
        try:
            logger.info(f"Getting data for question {question_id} via WrenUI GraphQL")

            # Execute SQL through WrenUI
            success, data = await self.execute_sql(sql, limit=500)

            if success:
                # Add question context
                data["question_id"] = question_id
                data["sql"] = sql
                data["source"] = "wren_ui_graphql"
                data["status"] = "success"

                return True, data
            else:
                return False, data

        except Exception as e:
            logger.error(f"Error getting question data: {e}")
            return False, {"error": str(e)}

    async def get_dataframe_from_sql(
        self,
        sql: str,
        limit: int = 50000,
        project_id: Optional[str] = None
    ) -> Tuple[bool, pd.DataFrame]:
        """
        Execute SQL and return results as a pandas DataFrame for analysis

        Args:
            sql: SQL query to execute
            limit: Maximum number of rows to return
            project_id: Optional project ID for multi-tenant scenarios

        Returns:
            (success, dataframe) with query results ready for analysis
        """
        try:
            logger.info(f"Executing SQL for DataFrame: {sql[:100]}...")

            success, data = await self.execute_sql(sql, limit=limit, project_id=project_id)

            if success and data.get("data"):
                # Convert to pandas DataFrame
                df = pd.DataFrame(data["data"], columns=data["columns"])

                # Basic data type inference for common patterns
                for col in df.columns:
                    if df[col].dtype == 'object':
                        # Try to convert date-like columns
                        if 'date' in col.lower() or 'time' in col.lower():
                            try:
                                df[col] = pd.to_datetime(df[col])
                            except:
                                pass
                        # Try to convert numeric-like columns
                        elif any(keyword in col.lower() for keyword in ['rate', 'revenue', 'amount', 'price', 'total', 'count', 'number']):
                            try:
                                df[col] = pd.to_numeric(df[col], errors='coerce')
                            except:
                                pass

                logger.info(f"DataFrame ready: {len(df)} rows, {list(df.columns)}")
                return True, df
            else:
                logger.error(f"Failed to get data: {data}")
                return False, pd.DataFrame()

        except Exception as e:
            logger.error(f"Error getting DataFrame from SQL: {e}")
            return False, pd.DataFrame()

    async def test_connection(self) -> bool:
        """
        Test connection to WrenUI GraphQL API

        Returns:
            True if connection successful, False otherwise
        """
        try:
            # Simple test query
            test_sql = "SELECT 1 as test_value"
            success, _ = await self.execute_sql(test_sql, limit=1)
            return success
        except Exception as e:
            logger.error(f"WrenUI connection test failed: {e}")
            return False


# Global instance
wren_ui_client = WrenUIClient()
