@echo off
REM ============================================================================
REM  KDAPT NewCharts-AntD5 — source + config zip backup
REM
REM  Thin launcher. All logic + the editable exclude lists live in
REM  backup_project.ps1 next to this file.
REM ============================================================================

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0backup_project.ps1"

if errorlevel 1 (
  echo.
  echo  Backup failed.
  pause
  exit /b 1
)

echo.
echo  Done.
pause
