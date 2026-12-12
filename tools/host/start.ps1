# Starts the RLGL control panel (Windows PowerShell / PowerShell 7).
#   .\start.ps1                       # try the game without hardware
#   .\start.ps1 --serial COM7         # with a CSI receiver
#   .\start.ps1 --list-ports
# Every flag is described by:  .\start.ps1 --help
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host ""
    Write-Host "This needs 'uv' (it fetches Python 3.12 and the libraries by itself)." -ForegroundColor Yellow
    Write-Host "Install it once, then open a NEW terminal and start again:"
    Write-Host ""
    Write-Host "    winget install --id astral-sh.uv -e"
    Write-Host ""
    Write-Host "Other ways: https://docs.astral.sh/uv/getting-started/installation/"
    exit 1
}

Push-Location (Join-Path $Root "apps\backend")
try {
    # The first start downloads Python and the libraries (a minute or two); later starts are instant.
    uv run --locked --no-dev python launcher.py @args
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
