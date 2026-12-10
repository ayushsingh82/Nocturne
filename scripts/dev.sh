#!/usr/bin/env bash
# One command for local development: the Python API (simulator mode, no AWS) and the Next.js dev server together.
#   scripts/dev.sh        then open http://localhost:3000   (Ctrl-C stops both)
# Real AWS instead of the simulator: NOC_TARGET=aws NOC_AGENT_MODE=bedrock scripts/dev.sh   (needs credentials)
set -euo pipefail
cd "$(dirname "$0")/.."
API_PORT="${API_PORT:-8000}"; WEB_PORT="${WEB_PORT:-3000}"
PY=backend/.venv/bin/python
[ -x "$PY" ] || { echo "missing backend/.venv: cd backend && uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e '.[dev]'"; exit 2; }
[ -d frontend/node_modules ] || (cd frontend && npm install)
PIDS=(); trap 'for p in "${PIDS[@]:-}"; do kill "$p" 2>/dev/null || true; done' EXIT INT TERM

PYTHONPATH=backend/src NOC_DB_PATH="${NOC_DB_PATH:-/tmp/noc-dev.db}" NOC_AGENT_MODE="${NOC_AGENT_MODE:-rules}" \
  "$PY" -m uvicorn noc.api.app:app --port "$API_PORT" --reload --reload-dir backend/src --log-level warning &
PIDS+=($!)
echo "API:      http://127.0.0.1:$API_PORT   (built-in console at /ui/)"
echo "Frontend: http://localhost:$WEB_PORT"
cd frontend && NOC_API_URL="http://127.0.0.1:$API_PORT" npm run dev -- -p "$WEB_PORT"
