param(
  [Parameter(Mandatory = $true)]
  [string]$ProjectDir,

  [Parameter(Mandatory = $true)]
  [ValidateSet("backend", "frontend")]
  [string]$Service
)

$ErrorActionPreference = "Stop"
$ProjectDir = (Resolve-Path -LiteralPath $ProjectDir).Path.TrimEnd("\")
Set-Location -LiteralPath $ProjectDir

if ($Service -eq "backend") {
  $Host.UI.RawUI.WindowTitle = "ISCC Backend 8000"
  Write-Host "Starting backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
  & ".\.venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
  exit $LASTEXITCODE
}

$Host.UI.RawUI.WindowTitle = "ISCC Frontend 5173"
Write-Host "Starting frontend on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
& npm.cmd run dev
exit $LASTEXITCODE
