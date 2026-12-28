#!/usr/bin/env bash
# Run the application as one local process, serving the built frontend.
set -euo pipefail
cd "$(dirname "$0")/.."
exec backend/.venv/bin/python -m app "$@"
