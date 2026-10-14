@echo off
REM Rebuild Wren Engine with Oracle SQL debugging enabled
echo ========================================
echo Rebuilding Wren Engine with Debug Logging
echo ========================================
echo.
echo IMPORTANT: Now building from LOCAL modified code!
echo   - Utils.java: Enhanced error logging
echo   - WrenPlanner.java: SQL transformation tracking
echo.

cd docker

echo.
echo [1/3] Rebuilding wren-engine from local source...
docker-compose build --no-cache wren-engine

echo.
echo [2/3] Stopping services...
docker-compose down

echo.
echo [3/3] Starting services...
docker-compose up -d

echo.
echo ========================================
echo Wren Engine rebuilt with debug logging!
echo ========================================
echo.
echo The following debug logging has been added:
echo   1. SQL parsing failures now show full SQL and error context
echo   2. WrenPlanner logs SQL at each transformation stage
echo   3. Each rewrite rule's output is logged
echo.
echo To view the debug logs:
echo   cd docker
echo   docker-compose logs -f wren-engine
echo.
echo Look for these markers in the logs:
echo   - "WREN PLANNER - ORIGINAL SQL:" (input from LLM)
echo   - "AFTER RULE X [RuleName]:" (each transformation)
echo   - "WREN PLANNER - FINAL SQL:" (output to database)
echo   - "FAILED TO PARSE SQL" (parsing errors with context)
echo.
