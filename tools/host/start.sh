#!/usr/bin/env bash
# Starts the RLGL control panel (Linux, macOS).
#   ./start.sh                       # try the game without hardware
#   ./start.sh --serial /dev/ttyUSB0 # with a CSI receiver
#   ./start.sh --list-ports
set -euo pipefail

if ! command -v uv >/dev/null 2>&1; then
    echo "This needs 'uv' (it fetches Python 3.12 and the libraries by itself)."
    echo "Install it once and start again:"
    echo
    echo "    curl -LsSf https://astral.sh/uv/install.sh | sh"
    echo
    echo "Other ways: https://docs.astral.sh/uv/getting-started/installation/"
    exit 1
fi

cd "$(dirname "$0")/apps/backend"
# The first start downloads Python and the libraries (a minute or two); later starts are instant.
exec uv run --locked --no-dev python launcher.py "$@"
