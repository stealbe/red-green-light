$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

function Invoke-Check {
    param(
        [string]$Name,
        [scriptblock]$Command
    )

    Write-Host "`nChecking $Name..." -ForegroundColor Cyan

    & $Command

    if ($LASTEXITCODE -ne 0) {
        throw "$Name failed"
    }

    Write-Host "$Name passed" -ForegroundColor Green
}

Push-Location "$Root/apps/web"

try {
    Invoke-Check "ESLint" { npm run lint }
    Invoke-Check "Prettier" { npm run format:check }
    Invoke-Check "TypeScript" { npm run typecheck }
    Invoke-Check "Vite Build" { npm run build }
}
finally {
    Pop-Location
}

Push-Location "$Root/apps/backend"

try {
    Invoke-Check "Ruff Lint" { uv run --locked ruff check . }
    Invoke-Check "Ruff Format" { uv run --locked ruff format --check . }
    Invoke-Check "Pytest" { uv run --locked python -m pytest -v }
}
finally {
    Pop-Location
}

Write-Host "`nAll checks passed" -ForegroundColor Green