# Quick Start: Oracle FETCH Debugging

## TL;DR

The Wren Engine **already supports** Oracle FETCH syntax. The issue is in the SQL transformation pipeline. We've added debug logging to find where it breaks.

## Quick Commands

### 1. Rebuild with Debug Logging

```bash
c:\KDAPT\WrenAI-main\rebuild_wren_engine_debug.bat
```

### 2. View Live Logs

```bash
cd c:\KDAPT\WrenAI-main\docker
docker-compose logs -f wren-engine | findstr /C:"WREN PLANNER" /C:"FAILED TO PARSE"
```

### 3. Save Full Logs

```bash
cd c:\KDAPT\WrenAI-main\docker
docker-compose logs wren-engine > c:\KDAPT\LogsSaved\wren_engine_debug.log
```

## What to Look For in Logs

### ✅ Good Signs

```
WREN PLANNER - ORIGINAL SQL:
SELECT * FROM table ORDER BY id FETCH FIRST 10 ROWS ONLY

AFTER RULE 1 [GenerateViewRewrite]:
(no change)

WREN PLANNER - FINAL SQL:
SELECT * FROM table ORDER BY id FETCH FIRST 10 ROWS ONLY
```

**Meaning:** SQL passes through unchanged - FETCH is preserved ✅

### ⚠️ Warning Signs

```
WREN PLANNER - ORIGINAL SQL:
SELECT * FROM model FETCH FIRST 10 ROWS ONLY

AFTER RULE 3 [WrenSqlRewrite]:
SELECT * FROM (SELECT ... FROM table) FETCH FIRST 10 ROWS ONLY
```

**Meaning:** Rewrite rule changed the query structure - check if FETCH is still valid

### ❌ Error Signs

```
FAILED TO PARSE SQL
========================================
SQL LENGTH: 1234
FULL SQL: SELECT * FROM table LIMIT 10 FETCH FIRST 5 ROWS ONLY
========================================
CONTEXT AT POSITION 593:
...LIMIT 10 FETCH FIRST 5 ROWS ONLY
           ^
```

**Meaning:** Invalid SQL - LIMIT and FETCH can't be used together

## Common Patterns

### Pattern 1: FETCH Preserved (Good)

```
ORIGINAL: SELECT * FROM model ORDER BY id FETCH FIRST 10 ROWS ONLY
RULE 1:   (no change)
RULE 2:   (no change)
RULE 3:   SELECT * FROM (expanded model) ORDER BY id FETCH FIRST 10 ROWS ONLY
RULE 4:   (no change)
FINAL:    SELECT * FROM (expanded model) ORDER BY id FETCH FIRST 10 ROWS ONLY
```

✅ **Result:** Query works!

### Pattern 2: FETCH Moved (Warning)

```
ORIGINAL: SELECT * FROM model FETCH FIRST 10 ROWS ONLY
RULE 3:   SELECT * FROM (SELECT ... FROM table FETCH FIRST 10 ROWS ONLY) model
FINAL:    SELECT * FROM (SELECT ... FROM table FETCH FIRST 10 ROWS ONLY) model
```

⚠️ **Result:** FETCH moved to subquery - may not work in all contexts

### Pattern 3: FETCH Duplicated (Error)

```
ORIGINAL: SELECT * FROM model FETCH FIRST 10 ROWS ONLY
RULE 3:   SELECT * FROM (SELECT ... FROM table) model FETCH FIRST 10 ROWS ONLY FETCH FIRST 10 ROWS ONLY
```

❌ **Result:** Duplicate FETCH clauses - parsing will fail

### Pattern 4: FETCH Lost (Error)

```
ORIGINAL: SELECT * FROM model FETCH FIRST 10 ROWS ONLY
RULE 3:   SELECT * FROM (SELECT ... FROM table) model
FINAL:    SELECT * FROM (SELECT ... FROM table) model
```

❌ **Result:** FETCH clause disappeared - pagination won't work

## Troubleshooting Steps

### Step 1: Verify Parser Works

```bash
# Run the test suite
cd wren-engine/wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0/wren-core-legacy
mvn test -Dtest=TestOracleFetchSyntax
```

**Expected:** All 9 tests pass ✅

### Step 2: Check LLM Output

Look for: `WREN PLANNER - ORIGINAL SQL:`

**Questions:**

- Is the SQL valid Oracle syntax?
- Is FETCH in the right position (after ORDER BY)?
- Are identifiers properly quoted?

### Step 3: Track Transformations

Look for: `AFTER RULE X [RuleName]:`

**Questions:**

- Which rule changes the SQL?
- Does the change preserve FETCH?
- Is FETCH still in a valid position after rewrite?

### Step 4: Check Final Output

Look for: `WREN PLANNER - FINAL SQL:`

**Questions:**

- Is FETCH still present?
- Is it in the correct position?
- Is the SQL valid?

## Quick Fixes

### Fix 1: LLM Generating Invalid SQL

**Problem:** FETCH without ORDER BY

```sql
-- WRONG
SELECT * FROM table FETCH FIRST 10 ROWS ONLY
```

**Solution:** Update LLM prompts to always include ORDER BY before FETCH

### Fix 2: Rewrite Rule Corrupting SQL

**Problem:** Rule adds FETCH to subquery

**Solution:** Modify the rewrite rule to:

1. Detect FETCH clauses
2. Remove FETCH before rewriting
3. Re-add FETCH to outer query after rewriting

### Fix 3: Use LIMIT Instead

**Problem:** FETCH keeps breaking

**Solution:** Update LLM prompts to use LIMIT instead:

```sql
-- Instead of FETCH
SELECT * FROM table ORDER BY id LIMIT 10

-- Oracle 12c+ supports both!
```

## Files to Check

### If Parser Issue

- `wren-core-legacy/trino-parser/src/main/antlr4/io/trino/sql/parser/SqlBase.g4`
- Look for: `FETCH (FIRST | NEXT)` rule

### If Rewrite Issue

- `wren-core-legacy/wren-base/src/main/java/io/wren/base/sqlrewrite/WrenSqlRewrite.java`
- `wren-core-legacy/wren-base/src/main/java/io/wren/base/sqlrewrite/MetricRollupRewrite.java`
- `wren-core-legacy/wren-base/src/main/java/io/wren/base/sqlrewrite/GenerateViewRewrite.java`

### If LLM Issue

- `wren-ai-service/prompts/generation/sql/text_to_sql_rules.txt`
- `wren-ai-service/prompts/generation/sql/system.txt`

## Success Criteria

✅ **Test suite passes:** All 9 Oracle FETCH tests pass
✅ **Logs show preservation:** FETCH appears in ORIGINAL and FINAL SQL
✅ **Queries execute:** No parsing errors in production
✅ **Results correct:** Pagination works as expected

## Need Help?

1. **Save the logs:**

   ```bash
   docker-compose logs wren-engine > debug.log
   ```

2. **Look for these sections:**
   - WREN PLANNER - ORIGINAL SQL
   - AFTER RULE outputs
   - WREN PLANNER - FINAL SQL
   - FAILED TO PARSE SQL (if error)

3. **Share:**
   - The ORIGINAL SQL
   - The FINAL SQL
   - Which rule changed it
   - The error message

## Summary

🎯 **Goal:** Find which rewrite rule corrupts Oracle FETCH syntax

📊 **Tools:** Enhanced logging shows SQL at each transformation stage

🔍 **Method:** Compare ORIGINAL → RULE 1 → RULE 2 → RULE 3 → RULE 4 → FINAL

✅ **Success:** FETCH preserved through entire pipeline

Now rebuild and test! 🚀
