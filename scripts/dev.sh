#!/usr/bin/env bash
# Development mode: backend with auto-reload plus the Vite dev server. Ctrl+C stops both.
set -euo pipefail
cd "$(dirname "$0")/.."

export SOCSIM_PORT="${SOCSIM_PORT:-8420}"
export SOCSIM_ALLOWED_ORIGINS='["http://127.0.0.1:5173","http://localhost:5173"]'

trap 'trap - EXIT INT TERM; kill $(jobs -p) 2>/dev/null; wait' EXIT INT TERM
(cd backend && exec .venv/bin/python -m uvicorn --factory app.main:create_app \
  --host 127.0.0.1 --port "$SOCSIM_PORT" --reload --reload-dir app --no-access-log) &
(cd frontend && exec node node_modules/vite/bin/vite.js) &
wait -n
