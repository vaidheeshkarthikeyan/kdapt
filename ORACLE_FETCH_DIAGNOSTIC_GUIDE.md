# Oracle FETCH Syntax - Diagnostic Guide

## What We've Implemented

### 1. Enhanced Error Logging

**Location:** `wren-core-legacy/wren-base/src/main/java/io/wren/base/sqlrewrite/Utils.java`

When SQL parsing fails, you'll now see:

```
========================================
FAILED TO PARSE SQL
========================================
SQL LENGTH: 1234
FULL SQL: SELECT ... FETCH FIRST 10 ROWS ONLY
========================================
CONTEXT AT POSITION 593:
...ORDER BY "ID" FETCH FIRST 10 ROWS ONLY...
                 ^
========================================
```

### 2. SQL Transformation Tracking

**Location:** `wren-core-legacy/wren-base/src/main/java/io/wren/base/sqlrewrite/WrenPlanner.java`

Logs SQL at each transformation stage:

```
========================================
WREN PLANNER - ORIGINAL SQL:
SELECT * FROM model FETCH FIRST 10 ROWS ONLY
========================================
AFTER RULE 1 [GenerateViewRewrite]:
(no change)
----------------------------------------
AFTER RULE 2 [MetricRollupRewrite]:
(no change)
----------------------------------------
AFTER RULE 3 [WrenSqlRewrite]:
SELECT * FROM (SELECT ... FROM table) model FETCH FIRST 10 ROWS ONLY
----------------------------------------
AFTER RULE 4 [EnumRewrite]:
(no change)
----------------------------------------
WREN PLANNER - FINAL SQL:
SELECT * FROM (SELECT ... FROM table) model FETCH FIRST 10 ROWS ONLY
========================================
```

### 3. Test Suite

**Location:** `wren-core-legacy/wren-base/src/test/java/io/wren/base/sqlrewrite/TestOracleFetchSyntax.java`

Tests all Oracle FETCH variations:

- `FETCH FIRST N ROWS ONLY`
- `FETCH NEXT N ROWS ONLY`
- `OFFSET N ROWS FETCH NEXT M ROWS ONLY`
- `FETCH FIRST N ROWS WITH TIES`
- Complex queries with JOINs, WHERE, GROUP BY

## How to Use the Diagnostic Tools

### Step 1: Rebuild with Debug Logging

```bash
# Run the debug rebuild script
c:\KDAPT\WrenAI-main\rebuild_wren_engine_debug.bat
```

This will:

1. Rebuild the Wren Engine with enhanced logging
2. Restart all services
3. Enable detailed SQL transformation tracking

### Step 2: Reproduce the Error

1. Open WrenAI UI
2. Submit a query that triggers the FETCH error
3. Wait for the error to occur

### Step 3: Capture the Logs

```bash
cd c:\KDAPT\WrenAI-main\docker
docker-compose logs wren-engine > wren_engine_debug.log
```

### Step 4: Analyze the Logs

Look for these key markers:

#### A. Original SQL from LLM

```
WREN PLANNER - ORIGINAL SQL:
```

This shows what the LLM generated. Check if it's valid Oracle SQL.

#### B. Transformation Steps

```
AFTER RULE 1 [GenerateViewRewrite]:
AFTER RULE 2 [MetricRollupRewrite]:
AFTER RULE 3 [WrenSqlRewrite]:
AFTER RULE 4 [EnumRewrite]:
```

Look for where the SQL changes. One of these rules might be corrupting the FETCH clause.

#### C. Parsing Failures

```
FAILED TO PARSE SQL
```

This shows the exact SQL that failed to parse, with context around the error position.

## What to Look For

### Scenario 1: FETCH in Wrong Position

**Symptom:** Error at position 593, FETCH appears after invalid clause

**Example:**

```sql
-- WRONG: FETCH after a subquery without ORDER BY
SELECT * FROM (SELECT ...) FETCH FIRST 10 ROWS ONLY
```

**Fix:** Ensure FETCH only appears after ORDER BY in the main query

### Scenario 2: FETCH Clause Duplicated

**Symptom:** Multiple FETCH clauses in one query

**Example:**

```sql
-- WRONG: Two FETCH clauses
SELECT * FROM table FETCH FIRST 5 ROWS ONLY FETCH FIRST 10 ROWS ONLY
```

**Fix:** Identify which rewrite rule is adding extra FETCH clauses

### Scenario 3: FETCH with Invalid Syntax

**Symptom:** FETCH keyword used incorrectly

**Example:**

```sql
-- WRONG: Missing ROWS keyword
SELECT * FROM table FETCH FIRST 10 ONLY

-- WRONG: Invalid keyword combination
SELECT * FROM table FETCH 10 ROWS ONLY
```

**Fix:** Ensure LLM generates correct FETCH syntax

### Scenario 4: FETCH in Subquery

**Symptom:** FETCH appears in a CTE or subquery where it's not supported

**Example:**

```sql
-- WRONG: FETCH in CTE (may not be supported by all databases)
WITH cte AS (
  SELECT * FROM table FETCH FIRST 10 ROWS ONLY
)
SELECT * FROM cte
```

**Fix:** Move FETCH to outer query or use LIMIT in subqueries

## Running the Test Suite

To verify FETCH syntax works in the parser:

```bash
cd c:\KDAPT\WrenAI-main\wren-engine\wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0\wren-core-legacy

# Run the Oracle FETCH tests
mvn test -Dtest=TestOracleFetchSyntax
```

Expected output:

```
✓ Simple FETCH FIRST syntax works
✓ FETCH NEXT syntax works
✓ FETCH with ORDER BY works
✓ OFFSET with FETCH works
✓ FETCH WITH TIES works
✓ Oracle-style quoted identifiers with FETCH works
✓ Complex Oracle query with FETCH works
✓ LIMIT syntax still works
✓ OFFSET...LIMIT syntax works

Tests run: 9, Failures: 0, Errors: 0, Skipped: 0
```

If any tests fail, it means the parser itself has issues with FETCH syntax.

## Common Issues and Solutions

### Issue 1: "mismatched input 'FETCH'. Expecting: '::', <EOF>"

**Diagnosis:**

- Check the "CONTEXT AT POSITION" in the error log
- See what comes BEFORE the FETCH keyword
- Verify FETCH is in a valid position

**Solutions:**

1. Ensure FETCH comes after ORDER BY
2. Check if FETCH is in the main query, not a subquery
3. Verify no duplicate FETCH clauses

### Issue 2: FETCH Clause Disappears After Rewrite

**Diagnosis:**

- Compare "ORIGINAL SQL" vs "FINAL SQL" in logs
- Identify which rule removes FETCH

**Solutions:**

1. Update the problematic rewrite rule to preserve FETCH
2. Add FETCH clause back after rewriting
3. Use LIMIT instead if FETCH can't be preserved

### Issue 3: FETCH Appears in Invalid Context After Rewrite

**Diagnosis:**

- Check each "AFTER RULE" output
- Find where FETCH moves to wrong position

**Solutions:**

1. Fix the rewrite rule that moves FETCH
2. Ensure rewrite rules understand FETCH syntax
3. Add special handling for Oracle FETCH clauses

## Next Steps After Diagnosis

### If Parser Issue (Unlikely)

- The grammar already supports FETCH
- File a bug report with Trino project
- Consider using LIMIT as workaround

### If Rewrite Rule Issue (Most Likely)

1. Identify the problematic rule from logs
2. Examine the rule's source code
3. Add FETCH preservation logic
4. Test with the test suite

### If LLM Issue

1. Update prompts to generate valid FETCH syntax
2. Add examples of correct FETCH usage
3. Validate LLM output before sending to engine

## Contact Information

If you need help analyzing the logs:

1. Save the full log output
2. Note which transformation step shows the issue
3. Share the "ORIGINAL SQL" and "FINAL SQL"
4. Include the error message with position

## Summary

The diagnostic tools will help you:

1. ✅ See exactly what SQL the LLM generates
2. ✅ Track how each rewrite rule transforms the SQL
3. ✅ Identify where FETCH syntax breaks
4. ✅ Pinpoint the exact cause of parsing errors
5. ✅ Verify the parser supports FETCH natively

**Remember:** The Wren Engine's parser ALREADY supports Oracle FETCH syntax. The issue is in the transformation pipeline, not the parser itself!
