@echo off
REM Rebuild and restart WrenAI services with Oracle fixes
echo ========================================
echo Rebuilding WrenAI with Oracle Support
echo ========================================

cd docker

echo.
echo [1/4] Rebuilding ibis-server with Decimal fix...
docker-compose build ibis-server

echo.
echo [2/4] Rebuilding wren-ai-service with updated prompts...
docker-compose build wren-ai-service

echo.
echo [3/4] Stopping services...
docker-compose down

echo.
echo [4/4] Starting services...
docker-compose up -d

echo.
echo ========================================
echo Oracle fixes applied successfully!
echo ========================================
echo.
echo FIXES APPLIED:
echo   1. Ibis Decimal bug fix (ibis-server)
echo   2. Enhanced LLM column validation (wren-ai-service)
echo   3. Oracle DataSource support (Rust + prompts)
echo.
echo Services starting... Check logs with:
echo   cd docker
echo   docker-compose logs -f ibis-server
echo   docker-compose logs -f wren-ai-service
echo.
