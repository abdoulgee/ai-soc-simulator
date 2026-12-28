#!/usr/bin/env bash
# Install dependencies for both halves of the application and build the frontend.
# Everything stays inside this repository. Override the interpreter with PYTHON=...
set -euo pipefail
cd "$(dirname "$0")/.."

python="${PYTHON:-python3}"
"$python" -c 'import sys; sys.exit(sys.version_info < (3, 12))' ||
  { echo "Python 3.12 or newer is required (set PYTHON=/path/to/python)." >&2; exit 1; }
node -e 'process.exit(Number(process.versions.node.split(".")[0]) < 22 ? 1 : 0)' ||
  { echo "Node.js 22 or newer is required." >&2; exit 1; }

[ -x backend/.venv/bin/python ] || "$python" -m venv backend/.venv
backend/.venv/bin/python -m pip install --quiet --editable 'backend[dev]'
(cd frontend && npm ci --no-fund && npm run build)
echo "Done. Start the application with scripts/start.sh"
