# Build Requirements - Wren-Engine Oracle Fix

## ✅ What You Have

### Required (You Have These)

- ✅ **Docker Desktop** - v28.4.0 installed and working
- ✅ **Modified Source Code** - ModelSqlRender.java with Oracle fix
- ✅ **Dockerfile.local** - Multi-stage build (compiles in Docker)
- ✅ **Maven Wrapper** - mvnw in wren-engine directory
- ✅ **Build Context** - Complete wren-engine codebase

### NOT Required (You Don't Need These)

- ❌ **Java JDK** - NOT installed (but not needed!)
- ❌ **Maven** - NOT installed (but not needed!)

## 🎯 How Build Works

### Method Used: Docker Multi-Stage Build

The `Dockerfile.local` uses a **multi-stage build**:

```dockerfile
# Stage 1: Build (has Maven + Java)
FROM maven:3.9-eclipse-temurin-21 AS builder
COPY . /build/
RUN mvn clean package -DskipTests

# Stage 2: Runtime (clean image)
FROM eclipse-temurin:21
COPY --from=builder /build/wren-server/target/*.jar ./
```

**What this means:**

1. First stage has Maven & Java 21 built-in
2. Compiles your modified ModelSqlRender.java
3. Second stage copies only the compiled JAR
4. **No local Java installation needed!**

## 📋 Verification

### Check Your Modifications Are There

Open: `ModelSqlRender.java` at line 296-349

You should see:

```java
// Line 296-297: NEW CODE
// Oracle compatibility: flatten nested SELECT patterns
String flattenedRefSql = flattenNestedSelects(refSql);

// Lines 306-349: NEW METHOD
private String flattenNestedSelects(String sql) {
    if (sql == null || sql.trim().isEmpty()) {
        return sql;
    }
    // ... flattening logic
}
```

**If you don't see this:** Your editor may need to refresh. Close and reopen the file.

### File Locations

```
c:\KDAPT\WrenAI-main\
├── wren-engine\
│   └── wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0\
│       └── wren-core-legacy\
│           ├── docker\
│           │   ├── Dockerfile.local ✅ (used for build)
│           │   └── Dockerfile (needs pre-built JAR)
│           ├── mvnw ✅ (Maven wrapper)
│           ├── pom.xml ✅ (build config)
│           └── wren-base\
│               └── src\main\java\io\wren\base\sqlrewrite\
│                   └── ModelSqlRender.java ✅ (MODIFIED)
│
├── rebuild_wren_engine_oracle.bat ✅ (run this)
└── docker\
    └── docker-compose.yaml (will be updated)
```

## 🚀 Build Process

### Step-by-Step

1. **Run the rebuild script:**

   ```bash
   cd c:\KDAPT\WrenAI-main
   .\rebuild_wren_engine_oracle.bat
   ```

2. **What happens:**

   ```
   [1/3] Docker downloads maven:3.9-eclipse-temurin-21 image
   [1/3] Compiles ModelSqlRender.java inside Docker
   [1/3] Packages as wren-server-executable.jar
   [2/3] Updates docker-compose.yaml to use local image
   [3/3] Restarts services with new image
   ```

3. **Time:** 5-10 minutes
   - First time: Longer (downloads Maven image)
   - Subsequent: Faster (uses cached layers)

## ⚠️ Common Issues

### Issue: "The term 'java' is not recognized"

**Solution:** Ignore this! You don't need Java installed. The script uses Docker.

### Issue: Docker build fails

**Check:**

- Docker Desktop is running
- You have internet connection (downloads Maven dependencies)
- You have ~2GB free disk space

### Issue: Don't see code changes in editor

**Solution:**

- Close and reopen ModelSqlRender.java
- Check line 296-349 for the new code
- VS Code: Click refresh icon in file explorer

## ✅ Success Indicators

After build completes, check:

1. **Docker image exists:**

   ```bash
   docker images | findstr wren-engine-oracle
   ```

   Should show: `wren-engine-oracle:local`

2. **Service is running:**

   ```bash
   cd docker
   docker-compose ps | findstr wren-engine
   ```

   Should show: `Up`

3. **Logs show flattening:**
   ```bash
   docker-compose logs wren-engine | findstr "Planned SQL"
   ```
   Should show: Flat CTEs (no triple nesting)

## 🔧 Rollback

If needed, restore original:

```bash
cd docker
copy docker-compose.yaml.backup docker-compose.yaml
docker-compose down
docker-compose up -d
```

## 📊 Build Comparison

| Method                 | Requires Java Installed | Requires Maven      | Works on Your System |
| ---------------------- | ----------------------- | ------------------- | -------------------- |
| **Maven (mvnw)**       | ✅ Yes - Java 21        | ❌ No (has wrapper) | ❌ Won't work        |
| **Docker Multi-Stage** | ❌ No                   | ❌ No               | ✅ **THIS ONE**      |
| **Pre-built JAR**      | ❌ No                   | ❌ No               | ❌ JAR doesn't exist |

## 📝 Summary

**You have everything needed:**

- ✅ Docker installed and working
- ✅ Modified source code in place
- ✅ Build script ready to run
- ✅ No Java installation required

**Next step:**

```bash
.\rebuild_wren_engine_oracle.bat
```

The build will compile the modified Java code inside Docker and deploy the Oracle-compatible version!
