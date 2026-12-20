#!/bin/bash
# Rampage RGB Keyboard Controller - one-step launcher
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$DIR"

if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python 3 not found. Please install Python 3."
    exit 1
fi

python3 cli.py status
echo ""
# Opens the running app if there is one, and skips ports used by other programs.
python3 cli.py ui --port "${PORT:-8765}" "$@"
