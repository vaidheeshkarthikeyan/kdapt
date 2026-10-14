# CRITICAL FIX: Docker Compose Configuration

## 🚨 Problem Discovered

The `docker-compose.yaml` was configured to use the **pre-built wren-engine image** from GitHub Container Registry:

```yaml
wren-engine:
  image: ghcr.io/canner/wren-engine:${WREN_ENGINE_VERSION} # ❌ WRONG!
```

This meant **ALL your code changes were being ignored!** The container was running the original unmodified code, not your debug-enabled version.

## ✅ Solution Applied

Updated `docker-compose.yaml` to **build from local source**:

```yaml
wren-engine:
  build:
    context: ../wren-engine/wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0/wren-core-legacy
    dockerfile: Dockerfile
  image: wren-engine-debug:local # ✅ CORRECT!
```

Now it matches the `ibis-server` configuration which was already building from local source.

## 📋 What Changed

### Before (WRONG):

- ❌ Pulled pre-built image from `ghcr.io/canner/wren-engine`
- ❌ Your code changes in `Utils.java` and `WrenPlanner.java` were **ignored**
- ❌ No debug logging appeared
- ❌ Running old code without your fixes

### After (CORRECT):

- ✅ Builds from local source: `wren-core-legacy/`
- ✅ Includes your modified `Utils.java` with enhanced error logging
- ✅ Includes your modified `WrenPlanner.java` with transformation tracking
- ✅ Debug logging will now appear
- ✅ Running YOUR code with all fixes

## 🔄 How to Rebuild Properly

```bash
cd c:\KDAPT\WrenAI-main
.\rebuild_wren_engine_debug.bat
```

This will:

1. Build wren-engine from **your local modified source**
2. Stop existing containers
3. Start new containers with **your debug-enabled code**

## 🎯 Why This Matters

### Without This Fix:

- Previous rebuilds were **pointless** - they rebuilt the image but docker-compose ignored it
- You were always running the **original unmodified code**
- Debug logging never appeared because it was never compiled into the running container
- All your Java changes were **not being used**

### With This Fix:

- Docker will **build from your local source code**
- Your debug logging will **actually run**
- You'll see `WREN PLANNER - ORIGINAL SQL:` markers
- You'll see `AFTER RULE X` transformation steps
- You'll see `FAILED TO PARSE SQL` with context when errors occur

## 📊 Verification

After rebuilding, check that it's using your code:

```bash
cd docker
docker-compose logs wren-engine | findstr "WREN PLANNER"
```

You should now see the debug markers when queries are processed!

## 🔍 How We Discovered This

Looking at the logs, we saw:

- Server started successfully
- Queries were being processed
- But **NO debug logging appeared**

The smoking gun was comparing:

- `ibis-server`: Uses `build:` directive ✅
- `wren-engine`: Uses `image:` directive ❌

This meant ibis-server was building from your modified code (with the Decimal fix), but wren-engine was pulling the pre-built image!

## 🚀 Next Steps

1. **Rebuild now:**

   ```bash
   .\rebuild_wren_engine_debug.bat
   ```

2. **Test a query** that uses FETCH or triggers an error

3. **Check logs** for debug output:

   ```bash
   cd docker
   docker-compose logs -f wren-engine
   ```

4. **Look for these markers:**
   - `========================================`
   - `WREN PLANNER - ORIGINAL SQL:`
   - `AFTER RULE 1 [GenerateViewRewrite]:`
   - `WREN PLANNER - FINAL SQL:`
   - `FAILED TO PARSE SQL` (if error occurs)

## 💡 Lesson Learned

**Always verify docker-compose is building from local source when you modify code!**

The pattern should be:

```yaml
service-name:
  build:
    context: ../path/to/source
    dockerfile: Dockerfile
  image: service-name:local # Tag it as local
```

NOT:

```yaml
service-name:
  image: registry/image:version # This ignores local changes!
```

---

**Status:** ✅ Fixed and ready to rebuild!
