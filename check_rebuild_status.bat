@echo off
echo Checking rebuild status...
echo.

cd docker

echo [1] Checking if services are running:
docker-compose ps

echo.
echo [2] Checking recent wren-engine logs:
docker-compose logs --tail=50 wren-engine

echo.
echo ========================================
echo To view live logs:
echo   docker-compose logs -f wren-engine
echo.
echo To test the debug logging:
echo   1. Submit a query through WrenAI UI
echo   2. Look for "WREN PLANNER" markers in logs
echo ========================================
