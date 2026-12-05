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
    Invoke-Check "Vitest" { npm run test }
    Invoke-Check "Vite Build" { npm run build }
    Invoke-Check "Landing Build" { npm run build:landing }
    if ($env:RLGL_E2E -eq "1") {
        Invoke-Check "Playwright" { npm run e2e }
        Invoke-Check "Playwright (landing)" { npm run e2e:landing }
    }
}
finally {
    Pop-Location
}

Push-Location "$Root/apps/backend"

try {
    Invoke-Check "Python Lint" {
        uv run --locked ruff check . ../../core
    }

    Invoke-Check "Python Format" {
        uv run --locked ruff format --check . ../../core
    }

    Invoke-Check "Python Tests" {
        uv run --locked python -m pytest tests ../../core/tests -v --import-mode=importlib
    }

    Invoke-Check "JSON Schema Export" {
        uv run --locked python ../../core/tools/export_schemas.py
    }

    Invoke-Check "Golden Traces Export" {
        uv run --locked python ../../core/tools/export_golden.py
    }
}
finally {
    Pop-Location
}

Write-Host "`nAll checks passed" -ForegroundColor Green