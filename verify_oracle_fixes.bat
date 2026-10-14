@echo off
REM Verify Oracle fixes are applied
echo ========================================
echo Verifying Oracle Fixes
echo ========================================

cd docker

echo.
echo [1/3] Checking if services are running...
docker-compose ps

echo.
echo [2/3] Checking ibis-server logs for Decimal patch...
echo Looking for: "Applied Ibis Oracle Decimal type fix" or startup success
docker-compose logs ibis-server | findstr /C:"Server started" /C:"Decimal" /C:"oracle"

echo.
echo [3/3] Checking wren-ai-service for prompt updates...
echo Verifying the service container was rebuilt recently
docker-compose ps wren-ai-service

echo.
echo ========================================
echo Verification Complete
echo ========================================
echo.
echo If you see errors above, run:
echo   c:\KDAPT\WrenAI-main\rebuild_oracle_fix.bat
echo.
