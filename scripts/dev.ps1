$Root = Split-Path -Parent $PSScriptRoot

Start-Process powershell.exe `
    -WorkingDirectory "$Root/apps/web" `
    -ArgumentList "-NoExit", "-Command", "npm run dev"

Start-Process powershell.exe `
    -WorkingDirectory "$Root/apps/backend" `
    -ArgumentList "-NoExit", "-Command", "uv run main.py"