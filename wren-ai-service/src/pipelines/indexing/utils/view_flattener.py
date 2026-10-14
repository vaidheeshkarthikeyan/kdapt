"""
View Statement Flattener for Oracle Compatibility

Transforms nested SELECT statements in view definitions to Oracle-compatible format.
This module processes view statements during the MDL indexing phase to ensure that
the LLM receives Oracle-compatible schema definitions.
"""

import logging
import re
from typing import Optional

logger = logging.getLogger("wren-ai-service")


def flatten_view_statement(statement: str) -> str:
    """
    Flatten nested SELECT statements to Oracle-compatible format.
    
    Handles common patterns:
    1. SELECT * FROM (SELECT ...) alias
    2. SELECT cols FROM (SELECT ...) WHERE ...
    3. Multiple levels of nesting
    
    Args:
        statement: Original view SQL statement (potentially nested)
        
    Returns:
        Flattened SQL statement compatible with Oracle
        
    Example:
        Input:  "SELECT * FROM (SELECT id, name FROM users WHERE active=1) u WHERE u.id > 10"
        Output: "SELECT id, name FROM users WHERE active=1 AND id > 10"
    """
    if not statement or not isinstance(statement, str):
        return statement
    
    original_statement = statement
    statement = statement.strip()
    
    try:
        # Pattern 1: Remove SELECT * FROM (subquery) alias pattern
        # Matches: SELECT * FROM (SELECT ...) alias [WHERE/ORDER/LIMIT]
        pattern1 = r'SELECT\s+\*\s+FROM\s+\(([^()]+(?:\([^)]*\)[^()]*)*)\)\s+\w+(?:\s+(WHERE|ORDER\s+BY|GROUP\s+BY|HAVING|LIMIT).+)?'
        match1 = re.match(pattern1, statement, re.IGNORECASE | re.DOTALL)
        
        if match1:
            inner_select = match1.group(1).strip()
            outer_clause = match1.group(2) if match1.group(2) else ""
            
            if outer_clause:
                # Merge WHERE conditions
                if outer_clause.upper().startswith('WHERE'):
                    if 'WHERE' in inner_select.upper():
                        # Combine WHERE clauses with AND
                        outer_condition = outer_clause[5:].strip()  # Remove 'WHERE'
                        flattened = f"{inner_select} AND ({outer_condition})"
                    else:
                        flattened = f"{inner_select} {outer_clause}"
                else:
                    flattened = f"{inner_select} {outer_clause}"
            else:
                flattened = inner_select
            
            logger.info(f"Flattened view (pattern 1): {original_statement[:50]}... -> {flattened[:50]}...")
            return flattened
        
        # Pattern 2: Remove SELECT cols FROM (subquery) alias pattern  
        # Matches: SELECT col1, col2 FROM (SELECT ...) alias
        pattern2 = r'SELECT\s+(.+?)\s+FROM\s+\(([^()]+(?:\([^)]*\)[^()]*)*)\)\s+(\w+)(?:\s+(WHERE|ORDER\s+BY|GROUP\s+BY|HAVING|LIMIT).+)?'
        match2 = re.match(pattern2, statement, re.IGNORECASE | re.DOTALL)
        
        if match2:
            outer_columns = match2.group(1).strip()
            inner_select = match2.group(2).strip()
            alias = match2.group(3).strip()
            outer_clause = match2.group(4) if match2.group(4) else ""
            
            # Check if outer columns are just aliases (alias.*)
            if re.match(rf'{alias}\.\*', outer_columns, re.IGNORECASE):
                # SELECT alias.* -> just use inner SELECT
                flattened = inner_select
                if outer_clause:
                    flattened = f"{flattened} {outer_clause}"
                
                logger.info(f"Flattened view (pattern 2): {original_statement[:50]}... -> {flattened[:50]}...")
                return flattened
            else:
                # Complex column selection - try to unwrap if columns reference the alias
                # Replace alias.column with just column
                modified_columns = re.sub(rf'{alias}\.(\w+)', r'\1', outer_columns, flags=re.IGNORECASE)
                
                # Try to merge: take columns from outer, rest from inner
                if 'SELECT' in inner_select.upper():
                    # Replace the column list in inner SELECT with outer columns
                    inner_modified = re.sub(
                        r'SELECT\s+.+?\s+FROM',
                        f'SELECT {modified_columns} FROM',
                        inner_select,
                        count=1,
                        flags=re.IGNORECASE
                    )
                    
                    if outer_clause:
                        inner_modified = f"{inner_modified} {outer_clause}"
                    
                    logger.info(f"Flattened view with column mapping: {original_statement[:50]}... -> {inner_modified[:50]}...")
                    return inner_modified
        
        # Pattern 3: Convert to CTE for complex cases
        # If statement has multiple subqueries, convert to WITH clause
        subquery_count = statement.upper().count('SELECT')
        if subquery_count > 2:
            logger.info(f"Complex view with {subquery_count} SELECTs, converting to CTE format")
            return convert_to_cte(statement)
        
        # No nested pattern detected, return as-is
        logger.debug(f"View statement appears flat, no transformation needed")
        return statement
        
    except Exception as e:
        logger.error(f"Error flattening view statement: {e}. Returning original.")
        return original_statement


def convert_to_cte(statement: str) -> str:
    """
    Convert nested SELECT to CTE (WITH clause) format for Oracle.
    
    CTEs are more Oracle-friendly than nested subqueries.
    
    Args:
        statement: Original nested SELECT statement
        
    Returns:
        CTE-formatted statement
        
    Example:
        Input:  "SELECT * FROM (SELECT id FROM users) u WHERE u.id > 10"
        Output: "WITH u AS (SELECT id FROM users) SELECT * FROM u WHERE u.id > 10"
    """
    try:
        # Match: SELECT ... FROM (subquery) alias [rest]
        pattern = r'SELECT\s+(.+?)\s+FROM\s+\((.+?)\)\s+(\w+)(.*)$'
        match = re.match(pattern, statement, re.IGNORECASE | re.DOTALL)
        
        if match:
            outer_select = match.group(1).strip()
            inner_query = match.group(2).strip()
            alias = match.group(3).strip()
            rest = match.group(4).strip()
            
            # Build CTE
            cte_statement = f"WITH {alias} AS ({inner_query}) SELECT {outer_select} FROM {alias}"
            if rest:
                cte_statement = f"{cte_statement} {rest}"
            
            logger.info(f"Converted to CTE: {statement[:50]}... -> {cte_statement[:50]}...")
            return cte_statement
        
        return statement
        
    except Exception as e:
        logger.error(f"Error converting to CTE: {e}")
        return statement


def simplify_view_for_oracle(statement: str, view_name: str = "") -> str:
    """
    Main entry point for view simplification.
    
    Applies multiple passes of flattening and optimization for Oracle compatibility.
    This function is called during MDL indexing to transform view statements before
    they are stored in the vector database.
    
    Args:
        statement: Original view SQL statement
        view_name: Optional view name for logging
        
    Returns:
        Oracle-compatible view statement
    """
    if not statement:
        return statement
    
    logger.debug(f"Simplifying view {view_name}: {statement[:100]}...")
    
    # Pass 1: Flatten nested SELECTs
    flattened = flatten_view_statement(statement)
    
    # Pass 2: If still complex, try CTE conversion
    if flattened.upper().count('SELECT') > 2:
        flattened = convert_to_cte(flattened)
    
    # Pass 3: Remove unnecessary parentheses around entire statement
    flattened = flattened.strip()
    if flattened.startswith('(') and flattened.endswith(')'):
        # Check if these are the outermost parentheses
        depth = 0
        can_remove = True
        for i, char in enumerate(flattened[1:-1], 1):
            if char == '(':
                depth += 1
            elif char == ')':
                depth -= 1
                if depth < 0 and i < len(flattened) - 1:
                    can_remove = False
                    break
        
        if can_remove and depth == 0:
            flattened = flattened[1:-1].strip()
    
    # Cleanup: normalize whitespace
    flattened = ' '.join(flattened.split())
    
    if flattened != statement:
        logger.info(f"View '{view_name}' simplified for Oracle compatibility")
        logger.debug(f"Original: {statement[:100]}...")
        logger.debug(f"Simplified: {flattened[:100]}...")
    
    return flattened
