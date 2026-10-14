# Oracle Support Fix for WrenAI

## Problem

The ibis-server's Rust bindings (wren-core-py) didn't support Oracle database, causing errors:

- `Serde JSON error: unknown variant 'ORACLE'` - when ibis-server tries to parse manifests
- ORA-00918 column ambiguity errors - from Wren Engine's CTE generation
- ORA-00904 invalid identifier errors (SYSDATE quoted) - from LLM-generated SQL

## Solution Implemented

### 1. Added Oracle to Rust DataSource Enum (ibis-server bindings)

**Files Modified:**

- `wren-engine/wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0/wren-core-base/manifest-macro/src/lib.rs`
  - Added `Oracle` variant to `DataSource` enum with alias "oracle"
  - This is used by the ibis-server's Python bindings (wren-core-py)
- `wren-engine/wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0/wren-core-base/src/mdl/manifest.rs`
  - Added `DataSource::Oracle => write!(f, "ORACLE")` to Display implementation

**Note:** Oracle was already supported in the Python code (`app/model/data_source.py`), but the Rust bindings didn't recognize it.

### 2. Updated LLM Prompts for Oracle

**File Modified:**

- `wren-ai-service/prompts/generation/sql/text_to_sql_rules.txt`
  - Added explicit rule: **NEVER quote SYSDATE or CURRENT_TIMESTAMP**
  - Added examples showing correct vs incorrect usage

### 3. Updated Docker Build Configuration

**File Modified:**

- `docker/docker-compose.yaml`
  - Changed ibis-server from pre-built image to local build
  - Added build context with Rust code changes (wren-core-base, wren-core-py, wren-core)
  - Image name: `wren-engine-ibis-oracle:local`
  - **Note:** wren-engine (Java service) doesn't need to be rebuilt - it's separate

## How to Deploy

### Rebuild and Restart Services

```bash
cd c:\KDAPT\WrenAI-main\docker

# Rebuild ibis-server with Oracle support
docker-compose build ibis-server

# Restart services
docker-compose down
docker-compose up -d

# Or restart just the affected services
docker-compose restart ibis-server wren-ai-service
```

### Verify the Fix

1. Check ibis-server logs for successful startup
2. Test Oracle queries - should no longer see "unknown variant ORACLE" error
3. Verify SYSDATE is not quoted in generated SQL

## Technical Details

### Architecture Understanding

**WrenAI has 3 separate services:**

1. **wren-engine** (Java-based) - Query planning and optimization
2. **ibis-server** (Python + Rust bindings) - Database connectivity via Ibis
3. **wren-ai-service** (Python) - LLM-powered SQL generation

**The Oracle error was in ibis-server's Rust bindings:**

- ibis-server uses `wren-core-py` (Rust library compiled to Python)
- `wren-core-py` depends on `wren-core-base` (Rust library with DataSource enum)
- The DataSource enum didn't include Oracle, causing deserialization errors

### What Was Changed

1. **Rust Enum Extension**: Added Oracle as a valid data source type in `wren-core-base`
2. **Serialization Support**: Added "oracle" alias for case-insensitive matching
3. **Display Formatting**: Added "ORACLE" uppercase display format
4. **Prompt Engineering**: Prevented LLM from quoting Oracle built-in functions
5. **Docker Build**: Configured local build to compile Rust changes into ibis-server

### Why This Works

- The ibis-server's Rust bindings now recognize "ORACLE" as a valid data source
- The manifest parser can deserialize Oracle connection info
- The LLM generates Oracle-compatible SQL (no quoted SYSDATE)
- The ibis-server can process Oracle queries (falls back to v2 API which works)

## Additional Fixes Applied (Round 2)

### 4. Fixed Ibis Oracle Decimal Type Bug

**File Modified:**

- `wren-engine/wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0/ibis-server/app/main.py`
  - Added monkey patch to fix Ibis Oracle backend bug
  - Converts Decimal objects to int for precision/scale parameters
  - Prevents `SignatureValidationError` when querying Oracle tables with DECIMAL columns
  - Removed logging to avoid correlation_id error at startup

### 5. Enhanced LLM Column Validation

**File Modified:**

- `wren-ai-service/prompts/generation/sql/text_to_sql_rules.txt`
  - Added **CRITICAL** rule at the top: ONLY USE COLUMNS THAT ACTUALLY EXIST
  - Provides explicit guidance on handling non-existent columns
  - Prevents ORA-00904 "invalid identifier" errors from LLM hallucinating column names
  - **IMPORTANT:** Requires rebuilding wren-ai-service container to take effect

## Known Limitations

- The Wren Engine v3 may still generate CTEs with column ambiguity issues (falls back to v2)
- Complex queries might need additional Oracle-specific handling
- Consider reporting remaining issues to WrenAI team

## Deployment Instructions

**CRITICAL:** You must rebuild BOTH services for all fixes to take effect:

```bash
# Run the rebuild script
c:\KDAPT\WrenAI-main\rebuild_oracle_fix.bat

# OR manually:
cd c:\KDAPT\WrenAI-main\docker
docker-compose build ibis-server wren-ai-service
docker-compose down
docker-compose up -d
```

**Why both services?**

- `ibis-server`: Contains the Decimal bug fix
- `wren-ai-service`: Contains the updated LLM prompts for column validation

## Next Steps

### Immediate (Deploy Fixes)

1. **Run rebuild script:** `rebuild_oracle_fix.bat` to apply all fixes
2. **Test basic queries:** Verify Oracle connection and simple queries work
3. **Monitor logs:** Watch for any errors in wren-ai-service and ibis-server

### If FETCH Errors Occur (Debug)

1. **Enable debug logging:** Run `rebuild_wren_engine_debug.bat`
2. **Reproduce error:** Submit query that triggers FETCH error
3. **Analyze logs:** Follow `ORACLE_FETCH_DIAGNOSTIC_GUIDE.md`
4. **Identify culprit:** Find which rewrite rule corrupts the SQL
5. **Fix the rule:** Update the specific rewrite rule to preserve FETCH

### Long-term (Optimization)

1. Test with various Oracle query patterns
2. Add more Oracle-specific test cases
3. Document Oracle SQL best practices
4. Consider contributing fixes upstream to WrenAI project

## Quick Reference

📚 **Documentation:**

- `IMPLEMENTATION_SUMMARY.md` - What we did and why
- `ORACLE_NATIVE_SQL_ANALYSIS.md` - Technical analysis of parser support
- `ORACLE_FETCH_DIAGNOSTIC_GUIDE.md` - How to debug FETCH issues
- `QUICK_START_ORACLE_DEBUG.md` - Quick commands and patterns

🔧 **Scripts:**

- `rebuild_oracle_fix.bat` - Deploy all fixes (both services)
- `rebuild_wren_engine_debug.bat` - Enable debug logging
- `verify_oracle_fixes.bat` - Check if fixes are applied

🧪 **Tests:**

- `TestOracleFetchSyntax.java` - Verify FETCH syntax works
- Run: `mvn test -Dtest=TestOracleFetchSyntax`

## Additional Fixes Applied (Round 3 - Oracle FETCH Debugging)

### 6. Enhanced SQL Parsing Error Logging

**File Modified:**

- `wren-core-legacy/wren-base/src/main/java/io/wren/base/sqlrewrite/Utils.java`
  - Added comprehensive error logging in `parseSql()` method
  - Shows full SQL statement when parsing fails
  - Displays context around error position
  - Helps diagnose Oracle FETCH syntax issues

### 7. SQL Transformation Pipeline Logging

**File Modified:**

- `wren-core-legacy/wren-base/src/main/java/io/wren/base/sqlrewrite/WrenPlanner.java`
  - Added logging for original SQL input
  - Logs output after each rewrite rule
  - Shows final SQL before execution
  - Helps identify which rule corrupts Oracle syntax

### 8. Oracle FETCH Syntax Test Suite

**File Created:**

- `wren-core-legacy/wren-base/src/test/java/io/wren/base/sqlrewrite/TestOracleFetchSyntax.java`
  - Comprehensive test suite for Oracle FETCH syntax
  - Tests FETCH FIRST, FETCH NEXT, OFFSET...FETCH
  - Verifies Oracle-style quoted identifiers work
  - Confirms LIMIT syntax still works for compatibility

### 9. Debug Rebuild Script

**File Created:**

- `rebuild_wren_engine_debug.bat`
  - Rebuilds Wren Engine with debug logging
  - Provides instructions for viewing logs
  - Lists debug markers to look for

## Key Discovery

**The Wren Engine ALREADY supports Oracle FETCH syntax!** The Trino parser grammar includes:

```antlr4
FETCH (FIRST | NEXT) (fetchFirst=rowCount)? (ROW | ROWS) (ONLY | WITH TIES)
```

The issue is NOT that FETCH is unsupported - it's that something in the SQL transformation pipeline is corrupting the SQL, causing FETCH to appear in an invalid context.

## Files Changed

1. `wren-engine/wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0/wren-core-base/manifest-macro/src/lib.rs`
2. `wren-engine/wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0/wren-core-base/src/mdl/manifest.rs`
3. `wren-ai-service/prompts/generation/sql/text_to_sql_rules.txt`
4. `docker/docker-compose.yaml`
5. `wren-engine/wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0/ibis-server/app/main.py` (Ibis Decimal bug fix)
6. `wren-core-legacy/wren-base/src/main/java/io/wren/base/sqlrewrite/Utils.java` (Debug logging)
7. `wren-core-legacy/wren-base/src/main/java/io/wren/base/sqlrewrite/WrenPlanner.java` (Transformation logging)
8. `wren-core-legacy/wren-base/src/test/java/io/wren/base/sqlrewrite/TestOracleFetchSyntax.java` (Test suite)
