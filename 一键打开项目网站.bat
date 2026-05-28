@echo off
chcp 65001 >nul
setlocal

set "PROJECT_DIR=%~dp0"
set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
set "SITE_URL=http://127.0.0.1:5173/"

echo Starting ISCC simulation website...
echo Project: %PROJECT_DIR%
echo To release ports later, run: 一键关闭项目网站.bat
echo.

start "ISCC Backend 8000" powershell -NoExit -ExecutionPolicy Bypass -Command "$project=$env:PROJECT_DIR; Set-Location -LiteralPath $project; if (-not (Test-Path '.\.venv\Scripts\python.exe')) { Write-Host 'Missing .venv\Scripts\python.exe. Please install backend dependencies first.' -ForegroundColor Red; Read-Host 'Press Enter to close'; exit 1 }; if (Test-NetConnection -ComputerName 127.0.0.1 -Port 8000 -InformationLevel Quiet) { Write-Host 'Backend already running on http://127.0.0.1:8000' -ForegroundColor Green; while ($true) { Start-Sleep -Seconds 3600 } } else { & '.\.venv\Scripts\python.exe' -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 }"

start "ISCC Frontend 5173" powershell -NoExit -ExecutionPolicy Bypass -Command "$project=$env:PROJECT_DIR; Set-Location -LiteralPath $project; if (-not (Test-Path '.\node_modules')) { Write-Host 'Missing node_modules. Please run npm install first.' -ForegroundColor Red; Read-Host 'Press Enter to close'; exit 1 }; if (Test-NetConnection -ComputerName 127.0.0.1 -Port 5173 -InformationLevel Quiet) { Write-Host 'Frontend already running on http://127.0.0.1:5173' -ForegroundColor Green; while ($true) { Start-Sleep -Seconds 3600 } } else { & npm.cmd run dev }"

powershell -NoProfile -ExecutionPolicy Bypass -Command "$url=$env:SITE_URL; $deadline=(Get-Date).AddSeconds(45); do { try { $response=Invoke-WebRequest -UseBasicParsing $url -TimeoutSec 2; if ($response.StatusCode -ge 200) { Start-Process $url; exit 0 } } catch {}; Start-Sleep -Seconds 1 } while ((Get-Date) -lt $deadline); Start-Process $url"

echo Website opening: %SITE_URL%
echo You can close this window.
timeout /t 3 >nul
