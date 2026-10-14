# Skip Transpile Feature

## Overview

The `skip_transpile` feature allows you to bypass the sqlglot transpilation step when executing queries through the Wren Engine. This can be useful for debugging, performance testing, or when you want to use the planned SQL directly without dialect conversion.

## How It Works

### Query Flow

**Normal Flow (skip_transpile=false):**

```
User SQL → Wren Planning → Planned SQL (Trino/DataFusion dialect) → Sqlglot Transpilation → Target Dialect SQL → Database Execution
```

**With skip_transpile=true:**

```
User SQL → Wren Planning → Planned SQL (Trino/DataFusion dialect) → Database Execution
```

**Important:** Planning always happens. The flag only skips the transpilation step.

### What Gets Skipped

- ✅ **Skipped**: Sqlglot transpilation from Trino/DataFusion dialect to target database dialect (Oracle, Postgres, MySQL, etc.)
- ❌ **NOT Skipped**: Wren planning/transformation (model resolution, column mapping, etc.)

## Usage

### 1. Query Parameter (v2 only)

```bash
POST /v2/connector/oracle/query?skipTranspile=true
```

### 2. Request Header (v2 and v3)

```bash
curl -H "X-Skip-Transpile: true" \
  -X POST http://localhost:8000/v3/connector/oracle/query
```

### 3. Environment Variable (global default)

```bash
export IBIS_SKIP_TRANSPILE=true
# or in .env file:
IBIS_SKIP_TRANSPILE=true
```

### 4. Docker Compose

```yaml
ibis-server:
  image: ghcr.io/canner/wren-engine-ibis:latest
  environment:
    IBIS_SKIP_TRANSPILE: "true"
```

### Precedence

```
Header > Query Param (v2 only) > Environment Variable > Default (false)
```

## Supported Endpoints

### v2 Endpoints

- ✅ `POST /v2/connector/{data_source}/query`
- ✅ `POST /v2/connector/{data_source}/dry-plan`
- ✅ `POST /v2/dry-plan`
- ✅ `POST /v2/connector/{data_source}/model-substitute`

### v3 Endpoints

- ✅ `POST /v3/connector/{data_source}/query`
- ✅ `POST /v3/connector/{data_source}/dry-plan`
- ✅ `POST /v3/dry-plan`

## Oracle Compatibility Concerns

### ⚠️ Critical: Dialect Mismatch

When `skip_transpile=true`, the planned SQL is in **Trino dialect** (v2) or **DataFusion dialect** (v3). This may cause issues with Oracle:

#### 1. **Identifier Quoting**

- **Trino**: Uses double quotes for identifiers: `"COLUMN_NAME"`
- **Oracle**: Quoted identifiers are case-sensitive. Unquoted identifiers are stored as UPPERCASE.
- **Issue**: If your Oracle columns were created unquoted (stored as UPPERCASE), but the planned SQL quotes them as `"column_name"`, Oracle will fail with "column not found".

**Example:**

```sql
-- Oracle table created as:
CREATE TABLE my_table (VOLUME NUMBER);

-- Planned SQL with skip_transpile=true might generate:
SELECT l."VOLUME" FROM my_table l

-- This works IF the column was created as "VOLUME" (quoted)
-- This FAILS if the column was created unquoted (stored as VOLUME uppercase)
```

#### 2. **Function Differences**

- **Trino functions** may not exist in Oracle or have different syntax:
  - `DATE_TRUNC()` → Oracle uses `TRUNC()`
  - `REGEXP_LIKE()` → Different parameter order
  - String concatenation: `||` vs `CONCAT()`

#### 3. **Data Type Casting**

- **Trino**: `CAST(x AS VARCHAR)`
- **Oracle**: `CAST(x AS VARCHAR2(4000))`
- **Issue**: Oracle requires explicit length for VARCHAR2

#### 4. **LIMIT vs ROWNUM**

- **Trino**: `SELECT * FROM table LIMIT 10`
- **Oracle**: `SELECT * FROM table WHERE ROWNUM <= 10` (or `FETCH FIRST 10 ROWS ONLY` in 12c+)

### Recommendations for Oracle

#### Option 1: Keep Transpilation Enabled (Default)

```bash
# Let sqlglot handle Oracle-specific syntax
POST /v2/connector/oracle/query
# skip_transpile defaults to false
```

#### Option 2: Use skip_transpile for Testing Only

```bash
# Test to see the planned SQL
POST /v2/connector/oracle/dry-plan?skipTranspile=true

# Then execute with transpilation
POST /v2/connector/oracle/query
# skip_transpile=false (default)
```

#### Option 3: Ensure Oracle Schema Compatibility

If you must use `skip_transpile=true`:

1. **Create Oracle tables with quoted identifiers** matching the planned SQL casing
2. **Avoid Trino-specific functions** in your Wren models
3. **Test thoroughly** with your specific schema

#### Option 4: Adjust Wren Planner Output

- Modify the Wren Core planner to generate Oracle-compatible SQL directly
- This requires changes to the `wren-core` Rust library (not in this repo)

## Debugging

### Check Planned SQL

```bash
# See what SQL the planner generates (without transpilation)
curl -X POST http://localhost:8000/v3/connector/oracle/dry-plan \
  -H "Content-Type: application/json" \
  -H "X-Skip-Transpile: true" \
  -d '{
    "manifestStr": "...",
    "sql": "SELECT * FROM my_model"
  }'
```

### Check Transpiled SQL

```bash
# See what SQL sqlglot generates for Oracle (with transpilation)
curl -X POST http://localhost:8000/v3/connector/oracle/dry-plan \
  -H "Content-Type: application/json" \
  -d '{
    "manifestStr": "...",
    "sql": "SELECT * FROM my_model"
  }'
```

### Compare Both

```bash
# 1. Get planned SQL (Trino dialect)
curl ... -H "X-Skip-Transpile: true" > planned.sql

# 2. Get transpiled SQL (Oracle dialect)
curl ... > transpiled.sql

# 3. Compare
diff planned.sql transpiled.sql
```

## Logs

The feature logs the resolved flag value at INFO level:

```
[v2] skip_transpile resolved to True (header=true, qp=False, env=False)
[v3] skip_transpile resolved to False (header=None, env=False)
[v2] dry-plan skip_transpile resolved to True (header=None, qp=True, env=False)
```

## Common Issues

### Issue 1: "Column not found" on Oracle

**Cause**: Identifier casing mismatch  
**Solution**: Either enable transpilation or ensure Oracle columns match the planned SQL casing

### Issue 2: "Function does not exist"

**Cause**: Trino function not available in Oracle  
**Solution**: Enable transpilation or avoid Trino-specific functions in models

### Issue 3: Query works in v2 but fails in v3

**Cause**: v3 uses DataFusion planner which may generate slightly different SQL  
**Solution**: Use v2 or enable transpilation in v3

## Performance Considerations

- **Transpilation overhead**: Minimal (< 10ms for most queries)
- **Skipping transpilation**: Saves ~5-10ms but risks execution failures
- **Recommendation**: Only skip for debugging/testing, not production

## Summary

| Use Case                         | Recommended Setting                          |
| -------------------------------- | -------------------------------------------- |
| Production Oracle queries        | `skip_transpile=false` (default)             |
| Debugging planned SQL            | `skip_transpile=true`                        |
| Performance testing              | `skip_transpile=false` (overhead is minimal) |
| Testing Wren planner output      | `skip_transpile=true`                        |
| Oracle with quoted identifiers   | `skip_transpile=true` (if schema matches)    |
| Oracle with unquoted identifiers | `skip_transpile=false` (required)            |

## Questions?

If you encounter issues or have questions about this feature, please:

1. Check the logs for the resolved `skip_transpile` value
2. Compare planned vs transpiled SQL using dry-plan endpoints
3. Verify your Oracle schema matches the expected identifier casing
4. Consider whether you actually need to skip transpilation
