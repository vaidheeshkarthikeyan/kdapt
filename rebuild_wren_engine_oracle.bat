@echo off
setlocal enabledelayedexpansion

echo ========================================
echo Rebuilding Wren-Engine with Oracle Fix
echo ========================================
echo.
echo This will:
echo 1. Build Docker image (compiles Java inside Docker)
echo 2. No Java installation needed locally!
echo 3. Restart all services
echo.
echo Expected time: 5-10 minutes
echo ========================================
echo.

:: Check Docker is available
docker --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Docker is not installed or not in PATH
    echo Please install Docker Desktop and try again
    pause
    exit /b 1
)

:: Navigate to project root
cd /d "%~dp0"
echo Working directory: %CD%
echo.

:: Step 1: Build Docker image using multi-stage Dockerfile.local
echo [1/3] Building Docker image (compiling Java code inside Docker)...
echo This uses Dockerfile.local which has Maven + Java built-in
echo.

set "WREN_ENGINE_DIR=wren-engine\wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0\wren-core-legacy"

:: Build with Docker multi-stage build (no local Java needed!)
docker build ^
    --build-context gitroot=. ^
    -t wren-engine-oracle:local ^
    -f "%WREN_ENGINE_DIR%\docker\Dockerfile.local" ^
    "%WREN_ENGINE_DIR%"

if errorlevel 1 (
    echo.
    echo ========================================
    echo ERROR: Docker build failed!
    echo ========================================
    echo Common issues:
    echo - Docker service not running
    echo - Insufficient disk space
    echo - Network issues downloading dependencies
    echo.
    echo Check the error messages above for details.
    pause
    exit /b 1
)

echo.
echo ✓ Docker image built successfully with Oracle fix!
echo.

:: Step 2: Update docker-compose to use local image
echo [2/3] Updating docker-compose configuration...

:: Check if docker-compose.yaml exists
if not exist "docker\docker-compose.yaml" (
    echo ERROR: docker-compose.yaml not found at docker\docker-compose.yaml
    pause
    exit /b 1
)

:: Backup original docker-compose if not already backed up
if not exist "docker\docker-compose.yaml.backup" (
    copy "docker\docker-compose.yaml" "docker\docker-compose.yaml.backup" >nul
    echo ✓ Backed up original docker-compose.yaml
)

:: Update wren-engine service to use local image
powershell -Command "(Get-Content docker\docker-compose.yaml) -replace 'image: ghcr.io/canner/wren-engine.*', 'image: wren-engine-oracle:local' | Set-Content docker\docker-compose.yaml"

echo ✓ Updated docker-compose to use local image
echo.

:: Step 3: Restart services
echo [3/3] Restarting services with Oracle-fixed wren-engine...
cd docker

:: Stop existing containers
echo Stopping existing containers...
docker-compose down

:: Start with new image
echo Starting services with Oracle-compatible SQL generation...
docker-compose up -d

if errorlevel 1 (
    echo.
    echo ========================================
    echo ERROR: Failed to start services!
    echo ========================================
    pause
    exit /b 1
)

echo.
echo ========================================
echo ✓ Rebuild Complete!
echo ========================================
echo.
echo Services are now running with Oracle-compatible SQL generation.
echo.
echo What was changed:
echo - ModelSqlRender.java now has flattenNestedSelects() method
echo - Triple-nested SELECTs are automatically flattened
echo - Docker image: wren-engine-oracle:local
echo.
echo Next steps:
echo 1. Check logs: docker-compose logs wren-engine -f
echo 2. Look for flat CTE generation (no triple nesting)
echo 3. Submit a test query
echo 4. Verify Oracle execution succeeds
echo.
echo ========================================
echo.

:: Show recent logs
echo Recent wren-engine logs:
echo ----------------------------------------
docker-compose logs --tail=30 wren-engine

echo.
echo ========================================
echo To monitor live logs:
echo   cd docker
echo   docker-compose logs -f wren-engine
echo.
echo To restore original:
echo   copy docker-compose.yaml.backup docker-compose.yaml
echo   docker-compose down
echo   docker-compose up -d
echo ========================================
echo.

pause
