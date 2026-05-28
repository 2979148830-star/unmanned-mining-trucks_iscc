@echo off
chcp 65001 >nul
setlocal

set "PROJECT_DIR=%~dp0"
set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
set "START_SCRIPT=%PROJECT_DIR%\scripts\start-project.ps1"

echo Starting ISCC simulation website...
echo Project: %PROJECT_DIR%
echo.

if not exist "%START_SCRIPT%" (
  echo Missing startup helper: %START_SCRIPT%
  echo Please check whether the scripts folder exists.
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%START_SCRIPT%" -ProjectDir "%PROJECT_DIR%"
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
  echo.
  echo Startup failed. Run the close-project BAT first, then try again.
  pause
  exit /b %EXIT_CODE%
)

echo.
echo Website opened. To release ports later, run the close-project BAT.
ping -n 4 127.0.0.1 >nul
endlocal
