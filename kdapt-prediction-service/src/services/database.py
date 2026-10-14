from urllib.parse import quote
import asyncio
import pandas as pd
from typing import Dict, List, Optional, Any, Tuple
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
import asyncpg
import aiomysql
import aiosqlite
from contextlib import asynccontextmanager

from ..logger import logger
from ..config import settings


class DatabaseManager:
    """Async database manager for multiple database types"""

    def __init__(self):
        self.engine = None
        self.async_engine = None
        self.connection_pool = None
        self.database_type = None
        self.connection_string = None
        self._connection_lock = None
        
    async def connect(self, connection_string: str, database_type: str = "postgresql") -> bool:
        """
        Establish database connection
        
        Args:
            connection_string: Database connection string
            database_type: Type of database (postgresql, mysql, sqlite, etc.)
            
        Returns:
            True if connection successful, False otherwise
        """
        try:
            self.database_type = database_type.lower()

            # Normalize connection string for PostgreSQL
            if self.database_type in ["postgresql", "postgres"] and connection_string.startswith("postgres://"):
                connection_string = connection_string.replace("postgres://", "postgresql://", 1)
                self.database_type = "postgresql"  # Normalize to postgresql

            # Fix an unencoded '@' in the password part of the connection string
            scheme, sep, rest = connection_string.partition("://")
            if sep and rest.count("@") > 1:
                creds, _, host_part = rest.rpartition("@")
                user, _, pwd = creds.partition(":")
                connection_string = f"{scheme}://{user}:{quote(pwd, safe='')}@{host_part}"

            # Fix host configuration for docker networking
            if "192.168.3.46:7432" in connection_string:
                connection_string = connection_string.replace("192.168.3.46:7432", "postgres-kdapt:5432")

            # Ensure explicit driver specification for PostgreSQL
            if self.database_type == "postgresql" and "+psycopg2" not in connection_string and "+asyncpg" not in connection_string:
                connection_string = connection_string.replace("postgresql://", "postgresql+psycopg2://")

            # Store connection info for on-demand connections
            self.connection_string = connection_string

            # Debug logging for connection string
            logger.info(f"🔗 Final connection string: {connection_string.replace(connection_string.split('@')[0].split('//')[1], '[USER:PASS]')}")

            # Create sync engine for schema operations with conservative connection pooling
            self.engine = create_engine(
                connection_string,
                echo=settings.debug,
                pool_size=2,
                max_overflow=3,
                pool_timeout=30,
                pool_recycle=3600,
                pool_pre_ping=True
            )

            # Create async engine for data operations
            await self._create_async_engine()

            # Test connection
            await self._test_connection()

            logger.info(f"Connected to {database_type} database successfully")
            return True
            
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return False
    
    async def _create_async_engine(self) -> None:
        """Create async engine for current thread/event loop"""
        if not self.connection_string:
            return

        if self.database_type == "postgresql":
            async_conn_str = self.connection_string.replace("postgresql+psycopg2://", "postgresql+asyncpg://")
            self.async_engine = create_async_engine(
                async_conn_str,
                echo=settings.debug,
                pool_size=2,
                max_overflow=3,
                pool_timeout=30,
                pool_recycle=3600,
                pool_pre_ping=True
            )
        elif self.database_type == "mysql":
            async_conn_str = self.connection_string.replace("mysql://", "mysql+aiomysql://")
            self.async_engine = create_async_engine(
                async_conn_str,
                echo=settings.debug,
                pool_size=2,
                max_overflow=3,
                pool_timeout=30,
                pool_recycle=3600,
                pool_pre_ping=True
            )
        elif self.database_type == "sqlite":
            async_conn_str = self.connection_string.replace("sqlite://", "sqlite+aiosqlite://")
            self.async_engine = create_async_engine(async_conn_str, echo=settings.debug)

    async def _ensure_async_engine(self) -> None:
        """Ensure async engine exists for current thread/event loop"""
        if not self.async_engine and self.connection_string:
            # Create lock if it doesn't exist (per thread/loop)
            if self._connection_lock is None:
                self._connection_lock = asyncio.Lock()

            async with self._connection_lock:
                if not self.async_engine:  # Double-check locking pattern
                    try:
                        await self._create_async_engine()
                        logger.info("Created new async engine for current thread")
                    except Exception as e:
                        logger.error(f"Failed to create async engine: {e}")

    async def _test_connection(self) -> None:
        """Test database connection"""
        try:
            if self.async_engine:
                async with self.async_engine.begin() as conn:
                    await conn.execute(text("SELECT 1"))
            else:
                with self.engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
        except Exception as e:
            logger.warning(f"Connection test failed: {e}, will recreate on demand")
    
    async def disconnect(self) -> None:
        """Close database connections"""
        try:
            if self.async_engine:
                await self.async_engine.dispose()
            if self.engine:
                self.engine.dispose()
            logger.info("Database connections closed")
        except Exception as e:
            logger.error(f"Error closing database connections: {e}")
    
    async def fetch_data(self, query: str, params: Optional[Dict] = None,
                        parse_dates: Optional[List[str]] = None) -> pd.DataFrame:
        """
        Fetch data from database as pandas DataFrame

        Args:
            query: SQL query string
            params: Query parameters
            parse_dates: Columns to parse as dates

        Returns:
            DataFrame with query results
        """
        try:
            # Ensure async engine is available
            await self._ensure_async_engine()

            if self.async_engine:
                # Use async engine
                async with self.async_engine.begin() as conn:
                    result = await conn.execute(text(query), params or {})
                    rows = result.fetchall()
                    columns = result.keys()

                    # Convert to DataFrame
                    df = pd.DataFrame(rows, columns=columns)
            else:
                # Fallback to sync engine
                df = await asyncio.get_event_loop().run_in_executor(
                    None, pd.read_sql, query, self.engine
                )
            
            # Parse date columns if specified
            if parse_dates:
                for col in parse_dates:
                    if col in df.columns:
                        df[col] = pd.to_datetime(df[col], errors='coerce')
            
            logger.info(f"Fetched {len(df)} rows from database")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching data: {e}")
            raise
    
    async def execute_query(self, query: str, params: Optional[Dict] = None) -> Any:
        """
        Execute a query and return results

        Args:
            query: SQL query string
            params: Query parameters

        Returns:
            Query results
        """
        try:
            # Ensure async engine is available
            await self._ensure_async_engine()

            if self.async_engine:
                async with self.async_engine.begin() as conn:
                    result = await conn.execute(text(query), params or {})
                    return result
            else:
                with self.engine.connect() as conn:
                    result = conn.execute(text(query), params or {})
                    return result

        except Exception as e:
            logger.error(f"Error executing query: {e}")
            raise
    
    def get_schema_info(self) -> Dict[str, Any]:
        """
        Get database schema information
        
        Returns:
            Dictionary containing schema information
        """
        try:
            inspector = inspect(self.engine)
            
            schema_info = {
                'tables': {},
                'database_type': self.database_type
            }
            
            # Get table information
            for table_name in inspector.get_table_names():
                columns = inspector.get_columns(table_name)
                
                schema_info['tables'][table_name] = {
                    'columns': [col['name'] for col in columns],
                    'column_types': {col['name']: str(col['type']) for col in columns}
                }
            
            logger.info(f"Retrieved schema info for {len(schema_info['tables'])} tables")
            return schema_info
            
        except Exception as e:
            logger.error(f"Error getting schema info: {e}")
            return {'tables': {}, 'database_type': self.database_type}
    
    async def get_table_sample(self, table_name: str, limit: int = 100) -> pd.DataFrame:
        """
        Get a sample of data from a table
        
        Args:
            table_name: Name of the table
            limit: Number of rows to fetch
            
        Returns:
            DataFrame with sample data
        """
        try:
            query = f"SELECT * FROM {table_name} LIMIT {limit}"
            df = await self.fetch_data(query)
            return df
            
        except Exception as e:
            logger.error(f"Error getting table sample: {e}")
            return pd.DataFrame()
    
    async def validate_query(self, query: str) -> Tuple[bool, str]:
        """
        Validate SQL query without executing it
        
        Args:
            query: SQL query to validate
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            # Ensure async engine is available
            await self._ensure_async_engine()

            # Try to prepare/parse the query
            if self.async_engine:
                async with self.async_engine.begin() as conn:
                    # Use EXPLAIN to validate without executing
                    explain_query = f"EXPLAIN {query}"
                    await conn.execute(text(explain_query))
            else:
                with self.engine.connect() as conn:
                    explain_query = f"EXPLAIN {query}"
                    conn.execute(text(explain_query))
            
            return True, ""
            
        except Exception as e:
            return False, str(e)
    
    async def get_time_series_data(self, table: str, date_column: str, target_column: str,
                                  filters: Optional[str] = None, group_by: Optional[List[str]] = None) -> pd.DataFrame:
        """
        Fetch time series data for forecasting
        
        Args:
            table: Table name
            date_column: Date column name
            target_column: Target column name
            filters: WHERE clause filters
            group_by: GROUP BY columns
            
        Returns:
            DataFrame with time series data
        """
        try:
            # Build query
            select_cols = [date_column, target_column]
            if group_by:
                select_cols.extend(group_by)
            
            query = f"SELECT {', '.join(select_cols)} FROM {table}"
            
            if filters:
                query += f" WHERE {filters}"
            
            if group_by:
                query += f" GROUP BY {', '.join(group_by)}, {date_column}"
            
            query += f" ORDER BY {date_column}"
            
            # Fetch data with date parsing
            df = await self.fetch_data(query, parse_dates=[date_column])
            
            logger.info(f"Fetched time series data: {len(df)} rows")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching time series data: {e}")
            raise


# Global database manager instances
db_manager = DatabaseManager()  # For prediction service operations (kdapt database)
wren_db_manager = DatabaseManager()  # For Wren-AI questions data (karya-internal database)


# Utility functions for backward compatibility
async def get_engine():
    """Get database engine - backward compatibility"""
    return db_manager.engine


async def fetch_data(query: str, engine=None, parse_dates: Optional[List[str]] = None) -> pd.DataFrame:
    """Fetch data - backward compatibility"""
    if engine is None and db_manager.engine is None:
        raise ValueError("No database connection available")
    
    return await db_manager.fetch_data(query, parse_dates=parse_dates)