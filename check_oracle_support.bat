@echo off
echo ========================================
echo Checking Oracle Support in Running Containers
echo ========================================
echo.

cd docker

echo [1] Checking which images are running:
docker-compose ps

echo.
echo [2] Checking wren-engine image:
docker-compose images wren-engine

echo.
echo [3] Checking ibis-server image:
docker-compose images ibis-server

echo.
echo [4] Testing if Oracle is recognized as a data source:
echo    Checking wren-engine logs for Oracle references...
docker-compose logs wren-engine | findstr /i "oracle" | findstr /v "ORA-"

echo.
echo ========================================
echo Analysis:
echo ========================================
echo.
echo - If wren-engine image is from ghcr.io/canner: Oracle support depends on when image was built
echo - If ibis-server image is "wren-engine-ibis-oracle:local": Your Oracle fixes ARE deployed
echo - If wren-engine shows Oracle in logs: Recognition is working
echo.
echo To verify Oracle connection:
echo   1. Open WrenAI UI: http://localhost:3000
echo   2. Go to Settings ^> Data Sources
echo   3. Check if "Oracle" appears as an option
echo.
echo ========================================
    