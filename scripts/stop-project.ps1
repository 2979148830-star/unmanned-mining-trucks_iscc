param(
  [string]$ProjectDir = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Continue"

$ProjectDir = (Resolve-Path -LiteralPath $ProjectDir).Path.TrimEnd("\")
$Ports = @(5173, 8000)
$CurrentPid = $PID
$Stopped = New-Object System.Collections.Generic.HashSet[int]
$RunnerPath = Join-Path $PSScriptRoot "run-service.ps1"
$EscapedRunnerPath = [regex]::Escape($RunnerPath)

function Write-Step {
  param([string]$Message)
  Write-Host "[ISCC] $Message" -ForegroundColor Cyan
}

function Get-ChildProcessIds {
  param([int]$ParentId)
  Get-CimInstance Win32_Process -Filter "ParentProcessId=$ParentId" -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty ProcessId
}

function Stop-ProcessTree {
  param([int]$ProcessId)

  if ($ProcessId -eq $CurrentPid -or $Stopped.Contains($ProcessId)) {
    return
  }

  foreach ($childId in Get-ChildProcessIds -ParentId $ProcessId) {
    Stop-ProcessTree -ProcessId ([int]$childId)
  }

  $process = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
  if ($process) {
    Write-Step ("Stopping {0} PID {1}" -f $process.ProcessName, $ProcessId)
    Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
    [void]$Stopped.Add($ProcessId)
  }
}

Write-Step "Project directory: $ProjectDir"

$portProcessIds = foreach ($port in $Ports) {
  Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess
}

$projectProcessIds = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
  Where-Object {
    $commandLine = $_.CommandLine
    $_.ProcessId -ne $CurrentPid -and
    $commandLine -and
    $commandLine.Contains($ProjectDir) -and
    (
      $commandLine -match $EscapedRunnerPath -or
      $commandLine -match "uvicorn\s+backend\.app\.main:app" -or
      $commandLine -match "npm-cli\.js.*\brun\b.*\bdev\b" -or
      $commandLine -match "node_modules.*vite.*bin.*vite\.js"
    )
  } |
  Select-Object -ExpandProperty ProcessId

$allProcessIds = @($portProcessIds + $projectProcessIds) |
  Where-Object { $_ -and $_ -ne $CurrentPid } |
  Sort-Object -Unique

if (-not $allProcessIds) {
  Write-Host "No ISCC frontend/backend process found on ports 5173 or 8000." -ForegroundColor Yellow
} else {
  foreach ($processId in $allProcessIds) {
    Stop-ProcessTree -ProcessId ([int]$processId)
  }
}

Start-Sleep -Milliseconds 800

$remaining = foreach ($port in $Ports) {
  Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
}

if ($remaining) {
  Write-Host ""
  Write-Host "Some target ports are still occupied:" -ForegroundColor Red
  $remaining | Format-Table LocalAddress, LocalPort, OwningProcess -AutoSize
  exit 1
}

Write-Host ""
Write-Host "Project services closed. Ports 5173 and 8000 are free." -ForegroundColor Green
exit 0
