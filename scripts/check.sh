#!/usr/bin/env bash
# Run every lint, type and test check.
set -euo pipefail
cd "$(dirname "$0")/../backend"
.venv/bin/ruff format --check .
.venv/bin/ruff check .
.venv/bin/mypy
.venv/bin/pytest -q
cd ../frontend
npm run lint
npm run build
npm test
