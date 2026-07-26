#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEMO_DIR="$(cd "$SCRIPT_DIR/../demos/consensus-langgraph" && pwd)"
DEMO_PYTHON="$DEMO_DIR/.venv/bin/python"

if [[ ! -x "$DEMO_PYTHON" ]]; then
  echo "Demo dependencies are not installed."
  echo "Run:"
  echo "  cd \"$DEMO_DIR\""
  echo "  python3 -m venv .venv"
  echo "  .venv/bin/python -m pip install -r requirements.txt"
  exit 1
fi

cd "$DEMO_DIR"
exec "$DEMO_PYTHON" -m uvicorn app.api:app --host 127.0.0.1 --port 8788
