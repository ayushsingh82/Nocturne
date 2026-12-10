#!/usr/bin/env bash
# Boots the real stack locally and drives it with a real browser: Python API (simulator) + Next.js (production-style standalone
# server, as the container runs it) + headless Chrome. No AWS, no Docker. Exits non-zero if any check fails.
#
#   scripts/e2e_local.sh              # needs: backend/.venv, frontend/node_modules, Chrome (or CHROME=/path/to/chrome)
set -euo pipefail
cd "$(dirname "$0")/.."
API_PORT="${API_PORT:-8791}"; WEB_PORT="${WEB_PORT:-3091}"; CDP_PORT="${CDP_PORT:-9391}"
PY=backend/.venv/bin/python
[ -x "$PY" ] || { echo "missing backend/.venv (see backend/README.md)"; exit 2; }
[ -d frontend/node_modules ] || { echo "missing frontend/node_modules: cd frontend && npm install"; exit 2; }
CHROME="${CHROME:-}"
if [ -z "$CHROME" ]; then
  for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" google-chrome google-chrome-stable chromium chromium-browser; do
    if [ -x "$c" ] || command -v "$c" >/dev/null 2>&1; then CHROME="$c"; break; fi
  done
fi
[ -n "$CHROME" ] || { echo "no Chrome found: set CHROME=/path/to/chrome"; exit 2; }

TMP="$(mktemp -d)"; PIDS=()
cleanup() { for p in "${PIDS[@]:-}"; do kill "$p" 2>/dev/null || true; done; rm -rf "$TMP"; }
trap cleanup EXIT
wait_for() { for _ in $(seq 1 60); do curl -fs "$1" >/dev/null 2>&1 && return 0; sleep 0.5; done; echo "timed out waiting for $1"; tail -20 "$TMP"/*.log; return 1; }

echo "== API (simulator) on :$API_PORT"
PYTHONPATH=backend/src NOC_DB_PATH="$TMP/noc.db" NOC_AGENT_MODE=rules "$PY" -m uvicorn noc.api.app:app --port "$API_PORT" --log-level warning >"$TMP/api.log" 2>&1 &
PIDS+=($!); wait_for "http://127.0.0.1:$API_PORT/healthz"

echo "== frontend build + standalone server on :$WEB_PORT"
(cd frontend && npm run build >"$TMP/build.log" 2>&1) || { tail -30 "$TMP/build.log"; exit 1; }
mkdir -p "$TMP/web/.next" && cp -R frontend/.next/standalone/. "$TMP/web/" && cp -R frontend/.next/static "$TMP/web/.next/static"
(cd "$TMP/web" && NOC_API_URL="http://127.0.0.1:$API_PORT" NODE_ENV=production PORT="$WEB_PORT" HOSTNAME=127.0.0.1 node server.js >"$TMP/web.log" 2>&1) &
PIDS+=($!); wait_for "http://127.0.0.1:$WEB_PORT/"

echo "== Chrome (headless) on :$CDP_PORT"
"$CHROME" --headless=new --disable-gpu --remote-debugging-port="$CDP_PORT" --user-data-dir="$TMP/chrome" --window-size=1280,1800 about:blank >/dev/null 2>&1 &
PIDS+=($!); wait_for "http://127.0.0.1:$CDP_PORT/json"

echo "== end-to-end checks"
APP_URL="http://127.0.0.1:$WEB_PORT" CDP_PORT="$CDP_PORT" node frontend/tests/e2e/approve-flow.mjs
