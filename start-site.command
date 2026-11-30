#!/bin/sh
# Starts the AIMS site and opens it in your browser. Closing this window stops it.
cd "$(dirname "$0")" || exit 1
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; elif command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi
echo "Starting the AIMS site in your browser. Closing this window stops it."
"$PY" engine/serve.py 8090 --open || { echo "The site did not start."; read -r _; }
