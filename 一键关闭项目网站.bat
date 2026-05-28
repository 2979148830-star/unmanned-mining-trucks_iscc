@echo off
chcp 65001 >nul
setlocal

echo Closing ISCC simulation website services...
echo Target ports: 5173(frontend), 8000(backend)
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ports=@(5173,8000); " ^
  "$connections=@(); " ^
  "foreach ($port in $ports) { $connections += Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue }; " ^
  "$processIds=$connections | Select-Object -ExpandProperty OwningProcess -Unique; " ^
  "if (-not $processIds) { Write-Host 'No frontend/backend listeners found on ports 5173 or 8000.' -ForegroundColor Yellow } " ^
  "foreach ($processId in $processIds) { " ^
  "  $proc=Get-Process -Id $processId -ErrorAction SilentlyContinue; " ^
  "  if ($proc) { Write-Host ('Stopping {0} PID {1}' -f $proc.ProcessName,$processId) -ForegroundColor Cyan; Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue } " ^
  "}; " ^
  "$titles=@('ISCC Backend 8000','ISCC Frontend 5173'); " ^
  "$windows=Get-Process powershell,pwsh -ErrorAction SilentlyContinue | Where-Object { $title=$_.MainWindowTitle; $titles | Where-Object { $title -like ('*' + $_ + '*') } }; " ^
  "foreach ($window in $windows) { Write-Host ('Closing window {0} PID {1}' -f $window.MainWindowTitle,$window.Id) -ForegroundColor Cyan; Stop-Process -Id $window.Id -Force -ErrorAction SilentlyContinue }; " ^
  "Start-Sleep -Milliseconds 600; " ^
  "$remaining=@(); foreach ($port in $ports) { $remaining += Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue }; " ^
  "if ($remaining) { Write-Host 'Some target ports are still occupied. Please check the process list manually.' -ForegroundColor Red; $remaining | Format-Table LocalAddress,LocalPort,OwningProcess -AutoSize } else { Write-Host 'Project services closed. Ports 5173 and 8000 are free.' -ForegroundColor Green }"

echo.
pause
endlocal
