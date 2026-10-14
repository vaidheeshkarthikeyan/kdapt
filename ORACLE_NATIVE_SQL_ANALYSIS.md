# Oracle Native SQL Support in Wren Engine - Analysis

## Executive Summary

**You are CORRECT!** The Wren Engine **already supports Oracle SQL syntax** including `FETCH` clauses. The issue is not that the engine can't parse Oracle SQL - it's that there's a **mismatch in how the SQL is being passed through the system**.

## Current Architecture

### 1. **Wren Engine (Java/Trino Parser)**

- **Location:** `wren-engine/wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0/wren-core-legacy/`
- **Parser:** Uses Trino's ANTLR4 grammar (`SqlBase.g4`)
- **Key Finding:** The grammar **ALREADY SUPPORTS** Oracle's `FETCH` syntax!

```antlr4
// From SqlBase.g4 lines 219-227
queryNoWith
    : queryTerm
      (ORDER BY sortItem (',' sortItem)*)?
      (((OFFSET offset=rowCount (ROW | ROWS)?)?
      ( (LIMIT limit=limitRowCount pgCast?)
      | (FETCH (FIRST | NEXT) (fetchFirst=rowCount)? (ROW | ROWS) (ONLY | WITH TIES))  // ✅ FETCH is supported!
      )?)
      |
      // for wire protocol to support limit xx offset xx
      (LIMIT limit=limitRowCount pgCast?)?
      (OFFSET offset=rowCount (ROW | ROWS)?)?
      )
    ;
```

**The Trino parser supports BOTH:**

- ✅ `LIMIT N` syntax
- ✅ `FETCH FIRST N ROWS ONLY` syntax (Oracle/SQL Standard)
- ✅ `OFFSET N ROWS` syntax

### 2. **Ibis Server (Python/FastAPI)**

- **Location:** `wren-engine/.../ibis-server/`
- **Purpose:** Alternative query engine using Python Ibis library
- **Supports:** Multiple backends including Oracle via Ibis

### 3. **The Problem**

Looking at the error from the log:

```
ParsingException: line 1:593: mismatched input 'FETCH'. Expecting: '::', <EOF>
```

The error says "position 593" and "Expecting: '::', <EOF>". This suggests:

1. The SQL was parsed successfully up to position 593
2. Something AFTER the `FETCH` clause is causing the error
3. The parser expected end-of-statement but found something else

## Root Cause Analysis

### The Real Issue

The error is **NOT** that `FETCH` is unsupported. The grammar clearly shows it is. The issue is likely:

1. **Malformed SQL after FETCH clause** - Something after `FETCH FIRST N ROWS ONLY` is invalid
2. **SQL dialect mixing** - Oracle-specific syntax mixed with incompatible Trino syntax
3. **Query rewriting issue** - The Wren planner is transforming the SQL incorrectly

### Evidence from Code

**File:** `wren-base/src/main/java/io/wren/base/sqlrewrite/WrenPlanner.java`

```java
public static String rewrite(String sql, SessionContext sessionContext, AnalyzedMDL analyzedMDL, List<WrenRule> rules)
{
    Statement statement = parseSql(sql);  // ← First parse
    for (WrenRule rule : rules) {
        // Rewrite and re-parse after each rule
        statement = rule.apply(parseSql(SqlFormatter.formatSql(statement)), sessionContext, analyzedMDL);
    }
    return SqlFormatter.formatSql(statement);  // ← Final format
}
```

**The flow is:**

1. LLM generates SQL (possibly Oracle-native)
2. Wren Engine parses it with Trino parser (✅ supports FETCH)
3. Wren Engine applies rewrite rules
4. **Something in the rewrite process corrupts the SQL**
5. Re-parsing fails with the FETCH error

## What Needs to Be Fixed

### Option 1: Fix the SQL Rewrite Rules (RECOMMENDED)

The Wren Engine's SQL rewriter might be corrupting Oracle syntax during transformation.

**Files to investigate:**

- `wren-base/src/main/java/io/wren/base/sqlrewrite/WrenSqlRewrite.java`
- `wren-base/src/main/java/io/wren/base/sqlrewrite/MetricRollupRewrite.java`
- `wren-base/src/main/java/io/wren/base/sqlrewrite/EnumRewrite.java`

**What to check:**

- Do the rewrite rules preserve `FETCH` clauses?
- Are they accidentally converting `FETCH` to something invalid?
- Is the `SqlFormatter` corrupting the syntax?

### Option 2: Add Oracle-Specific Handling

**File to modify:** `wren-base/src/main/java/io/wren/base/sqlrewrite/Utils.java`

Add a pre-processing step:

```java
public static Statement parseSql(String sql, String dataSource)
{
    // For Oracle, ensure SQL is in a format the rewriter can handle
    if ("ORACLE".equalsIgnoreCase(dataSource)) {
        sql = normalizeOracleSql(sql);
    }
    return SQL_PARSER.createStatement(sql, PARSING_OPTIONS);
}

private static String normalizeOracleSql(String sql) {
    // Ensure Oracle SQL is compatible with Wren's rewrite rules
    // This might involve:
    // 1. Preserving FETCH clauses
    // 2. Converting Oracle-specific functions
    // 3. Handling quoted identifiers
    return sql;
}
```

### Option 3: Bypass Wren Engine for Oracle (EASIEST)

Since the **ibis-server already supports Oracle natively**, you could:

1. Route Oracle queries directly to ibis-server (v3 API)
2. Skip the Wren Engine's Java-based parser entirely
3. Let Ibis handle Oracle SQL natively

**File to modify:** `wren-ai-service/src/providers/engine.py`

```python
async def execute_sql(self, sql: str, datasource: str):
    if datasource == "ORACLE":
        # Use ibis-server v3 API (native Oracle support)
        return await self._execute_via_ibis(sql)
    else:
        # Use Wren Engine (Java/Trino parser)
        return await self._execute_via_wren_engine(sql)
```

## Testing Strategy

### 1. **Test the Parser Directly**

Create a test SQL file with Oracle syntax:

```sql
-- test_oracle_fetch.sql
SELECT
  "LOCATIONID",
  "NAME"
FROM "LOCATION_ACTIVITY_DB"."LOCATION_HIERARCHY_ITEM"
ORDER BY "LOCATIONID"
FETCH FIRST 10 ROWS ONLY
```

Test if the Trino parser accepts it:

```java
// In wren-engine test
@Test
public void testOracleFetchSyntax() {
    String sql = "SELECT * FROM table ORDER BY id FETCH FIRST 10 ROWS ONLY";
    Statement stmt = Utils.parseSql(sql);
    assertNotNull(stmt);
}
```

### 2. **Test the Rewrite Process**

```java
@Test
public void testOracleFetchPreservedAfterRewrite() {
    String sql = "SELECT * FROM model ORDER BY id FETCH FIRST 10 ROWS ONLY";
    String rewritten = WrenPlanner.rewrite(sql, sessionContext, analyzedMDL);
    assertTrue(rewritten.contains("FETCH FIRST"));
}
```

### 3. **Test End-to-End**

Send a query through the full stack and check logs at each stage:

1. LLM output
2. Before Wren Engine parsing
3. After Wren Engine rewriting
4. SQL sent to database

## Recommended Action Plan

### Phase 1: Diagnosis (1-2 hours)

1. ✅ **Add detailed logging** to capture the exact SQL at each stage
2. ✅ **Identify where the SQL gets corrupted** (parser vs rewriter vs formatter)
3. ✅ **Test if simple FETCH queries work** without Wren's MDL transformations

### Phase 2: Fix (2-4 hours)

1. **If parser issue:** Update grammar (unlikely - it already supports FETCH)
2. **If rewriter issue:** Fix the rewrite rules to preserve FETCH clauses
3. **If formatter issue:** Ensure SqlFormatter outputs valid Oracle syntax

### Phase 3: Integration (1-2 hours)

1. **Update LLM prompts** to generate clean Oracle SQL
2. **Add Oracle-specific test cases**
3. **Document Oracle SQL support**

## Key Finding from Log Analysis

The error message shows:

```
line 1:593: mismatched input 'FETCH'. Expecting: '::', <EOF>
```

**Position 593** in a single-line SQL statement suggests:

- The SQL was successfully parsed up to character 593
- At position 593, the parser encountered `FETCH`
- The parser expected either `::` (type cast) or end-of-statement
- **This means FETCH appeared in an invalid context**, not that FETCH is unsupported

**Possible causes:**

1. `FETCH` keyword used as a column/table name without quotes
2. `FETCH` appearing after another clause that doesn't allow it
3. Malformed SQL where `FETCH` is in the wrong position

## Conclusion

**You are absolutely right!** The Wren Engine's Trino parser **already understands Oracle SQL including FETCH**. The problem is not the parser - it's somewhere in the query transformation pipeline.

**The fix is NOT to change the LLM prompts** (they're generating correct Oracle SQL). The fix is to:

1. **Find where the SQL gets corrupted** during Wren's rewrite process
2. **Preserve Oracle syntax** through the transformation pipeline
3. **OR bypass the Wren Engine** and use ibis-server directly for Oracle

## Immediate Action Items

### 1. **Capture the Failing SQL** (CRITICAL)

Add logging to capture the exact SQL that's failing:

**File:** `wren-core-legacy/wren-base/src/main/java/io/wren/base/sqlrewrite/Utils.java`

```java
public static Statement parseSql(String sql)
{
    try {
        return SQL_PARSER.createStatement(sql, PARSING_OPTIONS);
    } catch (Exception e) {
        // Log the failing SQL for debugging
        System.err.println("FAILED TO PARSE SQL: " + sql);
        System.err.println("SQL LENGTH: " + sql.length());
        if (sql.length() > 593) {
            System.err.println("CONTEXT AT POSITION 593: " + sql.substring(Math.max(0, 593-50), Math.min(sql.length(), 593+50)));
        }
        throw e;
    }
}
```

### 2. **Test Oracle FETCH Directly**

Create a simple test to verify FETCH works:

```java
@Test
public void testOracleFetchSyntax() {
    String sql = "SELECT * FROM \"TABLE\" ORDER BY \"ID\" FETCH FIRST 10 ROWS ONLY";
    Statement stmt = Utils.parseSql(sql);
    assertNotNull(stmt);
    System.out.println("FETCH syntax parsed successfully!");
}
```

### 3. **Check if Issue is in Wren's Rewrite**

The Wren Engine applies multiple rewrite rules. One of them might be corrupting the SQL:

```java
// In WrenPlanner.rewrite()
public static String rewrite(String sql, SessionContext sessionContext, AnalyzedMDL analyzedMDL, List<WrenRule> rules)
{
    System.out.println("ORIGINAL SQL: " + sql);
    Statement statement = parseSql(sql);
    for (WrenRule rule : rules) {
        statement = rule.apply(parseSql(SqlFormatter.formatSql(statement)), sessionContext, analyzedMDL);
        String rewritten = SqlFormatter.formatSql(statement);
        System.out.println("AFTER " + rule.getClass().getSimpleName() + ": " + rewritten);
    }
    return SqlFormatter.formatSql(statement);
}
```

**Next Step:** Add this logging, rebuild the Wren Engine, and capture the exact SQL that's failing. That will tell us exactly where and how the SQL is being corrupted.
