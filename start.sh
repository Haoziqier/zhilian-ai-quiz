#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then exec .venv/bin/python -B app.py --open; fi
exec python3 -B app.py --open
