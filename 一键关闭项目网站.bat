@echo off
chcp 65001 >nul
setlocal

set "PROJECT_DIR=%~dp0"
set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
set "STOP_SCRIPT=%PROJECT_DIR%\scripts\stop-project.ps1"

echo Closing ISCC simulation website services...
echo Project: %PROJECT_DIR%
echo.

if not exist "%STOP_SCRIPT%" (
  echo Missing shutdown helper: %STOP_SCRIPT%
  echo Please check whether the scripts folder exists.
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%STOP_SCRIPT%" -ProjectDir "%PROJECT_DIR%"
set "EXIT_CODE=%ERRORLEVEL%"

echo.
pause
exit /b %EXIT_CODE%
