#!/bin/sh
# Serves the built site, with the Site maintenance buttons working on this computer.
#   sh serve.sh            this computer only, port 8080
#   sh serve.sh 9000       another port
#   sh serve.sh 8080 lan   other computers on your network can read the site too
# Run it only on a computer you alone use, and never behind a proxy (see README.md).
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; elif command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi
PORT="${1:-8080}"
if [ "$2" = "lan" ]; then exec "$PY" engine/serve.py "$PORT" lan; fi
exec "$PY" engine/serve.py "$PORT"
