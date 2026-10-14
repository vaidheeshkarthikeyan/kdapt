import json
import re
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import sqlparse
from sqlparse.sql import IdentifierList, Identifier
from sqlparse.tokens import Keyword, DML

from ..logger import logger


@dataclass
class QueryAnalysis:
    """Data class for query analysis results"""
    table_name: str
    date_column: str
    target_column: str
    filters: str
    group_by_columns: List[str]
    sql_query: str
    is_valid: bool
    error_message: str = ""


class QueryAnalyzer:
    """Natural language query analyzer for forecasting requests"""
    
    def __init__(self):
        self.common_date_columns = [
            'date', 'time', 'timestamp', 'created_at', 'updated_at',
            'order_date', 'sale_date', 'transaction_date', 'orderdate',
            'shipdate', 'duedate', 'modifieddate'
        ]
        
        self.common_target_columns = [
            'sales', 'revenue', 'amount', 'quantity', 'units', 'count',
            'profit', 'volume', 'price', 'total', 'sum', 'value',
            'orderqty', 'unitprice', 'linetotal', 'subtotal'
        ]
        
        self.table_patterns = {
            'sales': ['sales', 'orders', 'transactions', 'salesorderheader', 'salesorderdetail'],
            'inventory': ['inventory', 'stock', 'products', 'items'],
            'customer': ['customers', 'client', 'customer'],
            'financial': ['revenue', 'profit', 'financial', 'accounting']
        }
    
    async def analyze_query(self, query: str, database_schema: Optional[Dict] = None) -> QueryAnalysis:
        """
        Analyze natural language query and extract forecasting parameters
        
        Args:
            query: Natural language query
            database_schema: Optional database schema information
            
        Returns:
            QueryAnalysis object with extracted parameters
        """
        try:
            logger.info(f"Analyzing query: {query}")
            
            # Extract query components using rule-based approach
            table_name = self._extract_table_name(query, database_schema)
            date_column = self._extract_date_column(query, database_schema, table_name)
            target_column = self._extract_target_column(query, database_schema, table_name)
            filters = self._extract_filters(query)
            group_by_columns = self._extract_group_by_columns(query)
            
            # Generate SQL query
            sql_query = self._generate_sql_query(
                table_name, date_column, target_column, filters, group_by_columns
            )
            
            # Validate the analysis
            is_valid, error_message = self._validate_analysis(
                table_name, date_column, target_column
            )
            
            analysis = QueryAnalysis(
                table_name=table_name,
                date_column=date_column,
                target_column=target_column,
                filters=filters,
                group_by_columns=group_by_columns,
                sql_query=sql_query,
                is_valid=is_valid,
                error_message=error_message
            )
            
            logger.info(f"Query analysis completed: {analysis}")
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing query: {e}")
            return QueryAnalysis(
                table_name="",
                date_column="",
                target_column="",
                filters="",
                group_by_columns=[],
                sql_query="",
                is_valid=False,
                error_message=str(e)
            )
    
    def _extract_table_name(self, query: str, schema: Optional[Dict] = None) -> str:
        """Extract table name from query"""
        query_lower = query.lower()
        
        # If schema is provided, look for exact table matches
        if schema and 'tables' in schema:
            for table in schema['tables']:
                if table.lower() in query_lower:
                    return table
        
        # Rule-based table detection
        for category, patterns in self.table_patterns.items():
            for pattern in patterns:
                if pattern in query_lower:
                    # Return the most specific table name found
                    if schema and 'tables' in schema:
                        # Find best matching table from schema
                        matching_tables = [
                            t for t in schema['tables'] 
                            if pattern in t.lower()
                        ]
                        if matching_tables:
                            return matching_tables[0]
                    return pattern
        
        # Default fallback
        return "sales"  # Most common use case
    
    def _extract_date_column(self, query: str, schema: Optional[Dict] = None, table: str = "") -> str:
        """Extract date column from query"""
        query_lower = query.lower()
        
        # If schema is provided, look for date columns in the specific table
        if schema and 'tables' in schema and table:
            table_info = schema['tables'].get(table, {})
            if 'columns' in table_info:
                date_columns = [
                    col for col in table_info['columns']
                    if any(date_word in col.lower() for date_word in self.common_date_columns)
                ]
                if date_columns:
                    return date_columns[0]  # Return first date column found
        
        # Rule-based date column detection
        for date_col in self.common_date_columns:
            if date_col in query_lower:
                return date_col
        
        # Default fallback
        return "orderdate"
    
    def _extract_target_column(self, query: str, schema: Optional[Dict] = None, table: str = "") -> str:
        """Extract target column to predict"""
        query_lower = query.lower()
        
        # Look for prediction keywords
        prediction_keywords = [
            'predict', 'forecast', 'estimate', 'project'
        ]
        
        # Find what comes after prediction keywords
        for keyword in prediction_keywords:
            if keyword in query_lower:
                # Extract text after the keyword
                pattern = f"{keyword}\\s+(\\w+)"
                match = re.search(pattern, query_lower)
                if match:
                    potential_target = match.group(1)
                    # Check if it's a valid target column
                    if any(target in potential_target for target in self.common_target_columns):
                        return potential_target
        
        # If schema is provided, look for numeric columns
        if schema and 'tables' in schema and table:
            table_info = schema['tables'].get(table, {})
            if 'columns' in table_info:
                numeric_columns = [
                    col for col in table_info['columns']
                    if any(target_word in col.lower() for target_word in self.common_target_columns)
                ]
                if numeric_columns:
                    return numeric_columns[0]
        
        # Rule-based target detection
        for target_col in self.common_target_columns:
            if target_col in query_lower:
                return target_col
        
        # Default fallback
        return "orderqty"
    
    def _extract_filters(self, query: str) -> str:
        """Extract filter conditions from query"""
        query_lower = query.lower()
        filters = []
        
        # Extract "top N" patterns
        top_pattern = r'top\s+(\d+)\s+(\w+)'
        top_match = re.search(top_pattern, query_lower)
        if top_match:
            n = top_match.group(1)
            entity = top_match.group(2)
            # This would need to be translated to a proper SQL filter
            # For now, return a placeholder
            filters.append(f"LIMIT {n}")
        
        # Extract specific entity mentions
        customer_pattern = r'customer[s]?\s+([A-Z0-9, ]+)'
        customer_match = re.search(customer_pattern, query, re.IGNORECASE)
        if customer_match:
            customers = customer_match.group(1).split(',')
            customer_list = [f"'{c.strip()}'" for c in customers]
            filters.append(f"customercode IN ({','.join(customer_list)})")
        
        # Extract date ranges
        date_patterns = [
            r'last\s+(\d+)\s+(day|week|month|year)s?',
            r'past\s+(\d+)\s+(day|week|month|year)s?',
            r'next\s+(\d+)\s+(day|week|month|year)s?'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, query_lower)
            if match:
                number = match.group(1)
                unit = match.group(2)
                # Convert to SQL date filter (simplified)
                filters.append(f"orderdate >= CURRENT_DATE - INTERVAL '{number} {unit}'")
        
        return " AND ".join(filters) if filters else ""
    
    def _extract_group_by_columns(self, query: str) -> List[str]:
        """Extract grouping columns from query"""
        query_lower = query.lower()
        group_columns = []
        
        # Look for "by" or "per" keywords
        grouping_patterns = [
            r'by\s+(\w+)',
            r'per\s+(\w+)',
            r'for\s+each\s+(\w+)',
            r'group\s+by\s+(\w+)'
        ]
        
        for pattern in grouping_patterns:
            matches = re.findall(pattern, query_lower)
            group_columns.extend(matches)
        
        # Common grouping entities
        if 'customer' in query_lower:
            group_columns.append('customercode')
        if 'product' in query_lower:
            group_columns.append('productid')
        if 'region' in query_lower:
            group_columns.append('region')
        
        return list(set(group_columns))  # Remove duplicates
    
    def _generate_sql_query(self, table: str, date_col: str, target_col: str, 
                           filters: str, group_cols: List[str]) -> str:
        """Generate SQL query based on extracted components"""
        try:
            # Base SELECT clause
            select_cols = [date_col, target_col]
            select_cols.extend(group_cols)
            
            sql = f"SELECT {', '.join(select_cols)} FROM {table}"
            
            # Add WHERE clause if filters exist
            if filters:
                sql += f" WHERE {filters}"
            
            # Add ORDER BY for time series
            sql += f" ORDER BY {date_col}"
            
            return sql
            
        except Exception as e:
            logger.error(f"Error generating SQL: {e}")
            return ""
    
    def _validate_analysis(self, table: str, date_col: str, target_col: str) -> tuple:
        """Validate the extracted analysis components"""
        errors = []
        
        if not table:
            errors.append("Table name not identified")
        
        if not date_col:
            errors.append("Date column not identified")
        
        if not target_col:
            errors.append("Target column not identified")
        
        is_valid = len(errors) == 0
        error_message = "; ".join(errors) if errors else ""
        
        return is_valid, error_message
    
    def parse_sql_query(self, sql: str) -> Dict[str, Any]:
        """Parse existing SQL query to extract components"""
        try:
            parsed = sqlparse.parse(sql)[0]
            
            result = {
                'tables': [],
                'columns': [],
                'where_conditions': [],
                'order_by': [],
                'group_by': []
            }
            
            # Extract table names and columns (simplified parser)
            for token in parsed.flatten():
                if token.ttype is None and hasattr(token, 'tokens'):
                    # This is a more complex token, need to recurse
                    continue
                    
            return result
            
        except Exception as e:
            logger.error(f"Error parsing SQL: {e}")
            return {}