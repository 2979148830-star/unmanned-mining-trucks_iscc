param(
  [string]$ProjectDir = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Stop"

$ProjectDir = (Resolve-Path -LiteralPath $ProjectDir).Path.TrimEnd("\")
$FrontendUrl = "http://127.0.0.1:5173/"
$BackendUrl = "http://127.0.0.1:8000/docs"
$PythonPath = Join-Path $ProjectDir ".venv\Scripts\python.exe"

function Write-Step {
  param([string]$Message)
  Write-Host "[ISCC] $Message" -ForegroundColor Cyan
}

function Test-PortListening {
  param([int]$Port)
  return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Wait-HttpOk {
  param(
    [string]$Url,
    [int]$TimeoutSeconds = 75
  )

  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  do {
    try {
      $response = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 2
      if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
        return $true
      }
    } catch {
      Start-Sleep -Seconds 1
    }
  } while ((Get-Date) -lt $deadline)

  return $false
}

function Start-ProjectWindow {
  param(
    [string]$Service
  )

  $runner = Join-Path $PSScriptRoot "run-service.ps1"
  Start-Process `
    -FilePath "powershell.exe" `
    -WorkingDirectory $ProjectDir `
    -ArgumentList @(
      "-NoExit",
      "-ExecutionPolicy",
      "Bypass",
      "-File",
      "`"$runner`"",
      "-ProjectDir",
      "`"$ProjectDir`"",
      "-Service",
      $Service
    )

  Write-Step "Started $Service window."
}

function Ensure-BackendEnvironment {
  if (-not (Test-Path -LiteralPath $PythonPath)) {
    Write-Step "Python virtual environment not found. Creating .venv..."
    $pythonLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($pythonLauncher) {
      & py.exe -3 -m venv (Join-Path $ProjectDir ".venv")
    } else {
      & python -m venv (Join-Path $ProjectDir ".venv")
    }
  }

  if (-not (Test-Path -LiteralPath $PythonPath)) {
    throw "Cannot find $PythonPath after creating the virtual environment."
  }

  & $PythonPath -c "import fastapi, uvicorn, httpx" 2>$null
  if ($LASTEXITCODE -ne 0) {
    Write-Step "Backend dependencies missing. Installing requirements..."
    & $PythonPath -m pip install -r (Join-Path $ProjectDir "requirements.txt") | Out-Host
  } else {
    Write-Step "Backend dependencies are ready."
  }
}

function Ensure-FrontendEnvironment {
  $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
  if (-not $npm) {
    throw "npm.cmd was not found. Please install Node.js first."
  }

  if (-not (Test-Path -LiteralPath (Join-Path $ProjectDir "node_modules"))) {
    Write-Step "node_modules not found. Running npm install..."
    Push-Location $ProjectDir
    try {
      & npm.cmd install | Out-Host
    } finally {
      Pop-Location
    }
  }
}

Write-Step "Project directory: $ProjectDir"
Ensure-BackendEnvironment
Ensure-FrontendEnvironment

if (Test-PortListening 8000) {
  Write-Step "Backend port 8000 is already in use. Reusing the existing service."
} else {
  Start-ProjectWindow -Service "backend"
}

if (Test-PortListening 5173) {
  Write-Step "Frontend port 5173 is already in use. Reusing the existing service."
} else {
  Start-ProjectWindow -Service "frontend"
}

Write-Step "Waiting for backend..."
$backendReady = Wait-HttpOk -Url $BackendUrl -TimeoutSeconds 75

Write-Step "Waiting for frontend..."
$frontendReady = Wait-HttpOk -Url $FrontendUrl -TimeoutSeconds 75

if (-not $backendReady -or -not $frontendReady) {
  Write-Host ""
  Write-Host "Startup did not finish cleanly." -ForegroundColor Red
  Write-Host "Backend ready:  $backendReady"
  Write-Host "Frontend ready: $frontendReady"
  Write-Host "If ports are occupied by an old process, run 一键关闭项目网站.bat and try again." -ForegroundColor Yellow
  exit 1
}

Write-Step "Opening $FrontendUrl"
Start-Process $FrontendUrl
exit 0
