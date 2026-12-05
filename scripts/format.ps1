$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

function Invoke-Step {
    param([scriptblock]$Command)

    & $Command

    if ($LASTEXITCODE -ne 0) {
        throw "Formatting failed"
    }
}

Push-Location "$Root/apps/web"

try {
    Invoke-Step { npm run lint:fix }
    Invoke-Step { npm run format }
}
finally {
    Pop-Location
}

Push-Location "$Root/apps/backend"

try {
    Invoke-Step {
        uv run ruff check . ../../core --fix
    }

    Invoke-Step {
        uv run ruff format . ../../core
    }
}
finally {
    Pop-Location
}

Write-Host "Formatting completed" -ForegroundColor Green