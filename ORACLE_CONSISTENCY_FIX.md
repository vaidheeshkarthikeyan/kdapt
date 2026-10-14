# Oracle Consistency Issues - Root Cause & Solutions

## Problem Statement

Oracle database connection works sometimes but fails intermittently with errors like:

- **ORA-00918:** Ambiguous column errors
- **Parsing errors:** SQL syntax issues
- **Inconsistent behavior:** Same query works one time, fails the next

## Root Cause Analysis

### 1. SQL Transformation Pipeline

Wren-engine transforms SQL through multiple rewrite rules:

```
User Question → LLM → Generated SQL → WrenPlanner Rewrites → Final SQL → Oracle
```

One or more rewrite rules are creating Oracle-incompatible SQL, causing intermittent failures.

### 2. What We've Fixed So Far

#### ✅ Ibis-Server (Python) - DEPLOYED

- **Fixed:** Decimal type serialization bug
- **Added:** `IBIS_SKIP_TRANSPILE: "true"` to avoid SQLGlot transpilation
- **Location:** `c:\KDAPT\WrenAI-main\wren-engine\...\ibis-server\app\main.py`
- **Status:** Successfully rebuilt and deployed

#### ✅ Debug Logging (Java) - NOT DEPLOYED

- **Added:** Comprehensive SQL transformation logging in:
  - `wren-base/src/main/java/io/wren/base/sqlrewrite/WrenPlanner.java`
  - `wren-base/src/main/java/io/wren/base/sqlrewrite/Utils.java`
- **Purpose:** Track SQL at each rewrite stage to identify which rule corrupts Oracle SQL
- **Status:** Code modified but NOT deployed (requires Maven to build)

#### ✅ Prompt Engineering (Python) - NOT DEPLOYED

- **Updated:** `wren-ai-service/prompts/generation/sql/text_to_sql_rules.txt`
- **Added:** Oracle-specific SQL generation rules
- **Status:** Code modified but NOT deployed (uses pre-built wren-ai-service image)

## Solutions (Ordered by Ease)

### Option 1: Enable Existing Logging (NO BUILD REQUIRED)

Try setting JVM logging flags in docker-compose:

```yaml
wren-engine:
  environment:
    - JAVA_OPTS=-Dio.wren.base.sqlrewrite.level=DEBUG
```

Then restart and check logs for SQL transformation details.

### Option 2: Collect Error Patterns (NO BUILD REQUIRED)

1. **Document every failure:**

   ```powershell
   # When error occurs, immediately capture:
   docker-compose logs wren-engine > error_$(Get-Date -Format 'yyyyMMddHHmmss').log
   docker-compose logs ibis-server >> error_$(Get-Date -Format 'yyyyMMddHHmmss').log
   ```

2. **Identify patterns:**
   - Which queries always fail?
   - Which queries are intermittent?
   - What's common about failing queries (JOINs, subqueries, aggregations)?

3. **Test specific SQL:**
   Use the wren-engine preview endpoint directly:
   ```powershell
   curl -X POST http://localhost:8080/v1/mdl/preview `
     -H "Content-Type: application/json" `
     -d '{\"sql\": \"<your failing query>\", \"limit\": 10}'
   ```

### Option 3: Install Maven & Deploy Debug Logging (BEST BUT REQUIRES SETUP)

**Prerequisites:**

1. Install Maven: https://maven.apache.org/download.cgi
2. Add to PATH: `C:\Program Files\Apache\maven\bin`

**Build Steps:**

```powershell
cd C:\KDAPT\WrenAI-main
.\build_wren_engine_local.ps1 -SkipTests -Version "0.15.13-SNAPSHOT"

cd docker
docker-compose down
docker-compose up -d --no-build
```

**Benefits:**

- See SQL at each transformation stage
- Identify exact rewrite rule causing issues
- Target fix to specific rule

### Option 4: Use Pre-Built Image with Logging Flag (QUICKEST TEST)

Try adding verbose SQL logging to current setup:

```yaml
# In docker/docker-compose.yaml
wren-engine:
  environment:
    - LOG_LEVEL=DEBUG
    - WREN_SQL_DEBUG=true
```

## Recommended Immediate Actions

### Short-term (Today):

1. **Restart services with verbose logging:**

   ```powershell
   cd C:\KDAPT\WrenAI-main\docker
   docker-compose down
   # Add environment vars to docker-compose.yaml first
   docker-compose up -d
   ```

2. **Reproduce the error:**
   - Run queries that previously failed
   - Capture complete logs when error occurs

3. **Analyze logs for patterns:**
   ```powershell
   docker-compose logs wren-engine | Select-String "ORA-" -Context 20,5
   docker-compose logs wren-engine | Select-String "ParsingException" -Context 20,5
   ```

### Medium-term (This Week):

1. **Install Maven** to enable debug logging deployment
2. **Rebuild wren-engine** with debug code
3. **Identify problematic rewrite rule**
4. **Fix the specific rule** causing Oracle incompatibility

### Long-term (Ongoing):

1. **Add Oracle integration tests** to prevent regression
2. **Update rewrite rules** to be Oracle-aware
3. **Contribute fixes upstream** to WrenAI project

## Files Modified (Ready to Deploy)

| File                             | Purpose                     | Deployed? |
| -------------------------------- | --------------------------- | --------- |
| `ibis-server/app/main.py`        | Decimal fix, skip transpile | ✅ YES    |
| `wren-base/.../WrenPlanner.java` | SQL transformation logging  | ❌ NO     |
| `wren-base/.../Utils.java`       | Enhanced error context      | ❌ NO     |
| `wren-ai-service/prompts/...`    | Oracle SQL rules            | ❌ NO     |

## Key Insight

The intermittent nature suggests:

- **Not** a missing Oracle driver (would always fail)
- **Not** a connection issue (would always fail)
- **Likely** certain SQL patterns trigger problematic rewrite rules
- **Need** to trace SQL transformations to identify the specific rule

## Next Steps

**Tell me which option you want to pursue:**

1. **Quick test:** Try adding logging env vars to docker-compose (5 minutes)
2. **Pattern analysis:** Collect error logs and identify failure patterns (30 minutes)
3. **Full solution:** Install Maven and deploy debug logging (2 hours)
4. **Workaround:** Use Trino directly, bypassing wren-engine transformations

**What would you like to do?**
