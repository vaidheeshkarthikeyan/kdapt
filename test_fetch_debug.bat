@echo off
echo Testing FETCH syntax with debug logging...
echo.

REM Test query with FETCH syntax
curl -X POST http://localhost:8080/v1/mdl/preview ^
  -H "Content-Type: application/json" ^
  -d "{\"sql\": \"SELECT * FROM LOCATION_ACTIVITY_DB_LOCATION_HIERARCHY_ITEM ORDER BY NAME FETCH FIRST 10 ROWS ONLY\", \"limit\": 10}"

echo.
echo.
echo Check the logs for debug output:
echo   cd docker
echo   docker-compose logs wren-engine | findstr "WREN PLANNER"
