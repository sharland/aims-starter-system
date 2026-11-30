#!/bin/sh
# Builds the site into the site folder. Extra options are passed on, for example: sh build.sh --handover
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; elif command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi
"$PY" engine/build.py "$@" || { echo; echo "The build did not finish. If Python or its packages are missing, run: sh setup.sh"; exit 1; }
