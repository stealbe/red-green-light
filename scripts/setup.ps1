$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Push-Location "$Root/apps/web"

try {
    npm ci
    if ($LASTEXITCODE -ne 0) {
        throw "Frontend installation failed"
    }

    if (!(Test-Path ".env")) {
        Copy-Item ".env.example" ".env"
    }
}
finally {
    Pop-Location
}

Push-Location "$Root/apps/backend"

try {
    uv python install 3.12
    if ($LASTEXITCODE -ne 0) {
        throw "Python installation failed"
    }

    uv sync --locked
    if ($LASTEXITCODE -ne 0) {
        throw "Backend installation failed"
    }

    if (!(Test-Path ".env")) {
        Copy-Item ".env.example" ".env"
    }
}
finally {
    Pop-Location
}

Write-Host "Project setup completed" -ForegroundColor Green