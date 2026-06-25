#!/usr/bin/env bash
# Run the PEOS TUI.
cd "$(dirname "$0")" || exit 1
source .venv/bin/activate
exec python -m peos
