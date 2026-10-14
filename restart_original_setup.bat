@echo off
echo ========================================
echo Restarting with Original Configuration
echo ========================================
echo.
echo This will:
echo   1. Stop all services
echo   2. Start with pre-built wren-engine
echo   3. Keep ibis-server Oracle fix (working)
echo.

cd docker

echo [1/3] Stopping services...
docker-compose down

echo.
echo [2/3] Pulling latest images...
docker-compose pull wren-engine wren-ui wren-ai-service

echo.
echo [3/3] Starting services...
docker-compose up -d

echo.
echo ========================================
echo Services Started - Original Setup
echo ========================================
echo.
echo wren-engine:    Pre-built from ghcr.io/canner
echo ibis-server:    Local build with Oracle Decimal fix
echo wren-ai-service: Pre-built from ghcr.io/canner
echo wren-ui:        Pre-built from ghcr.io/canner
echo.
echo Check status:
docker-compose ps
echo.
echo View logs:
echo   docker-compose logs -f wren-engine
echo.
echo Access UI: http://localhost:3000
echo ========================================
