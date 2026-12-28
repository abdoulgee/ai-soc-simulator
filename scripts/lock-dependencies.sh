#!/usr/bin/env bash
# Pin the exact Python dependencies of a release, with hashes, in packaging/requirements.txt.
# Existing pins are kept while they satisfy pyproject.toml. Add --upgrade to renew them all.
set -euo pipefail
cd "$(dirname "$0")/.."

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
"${PYTHON:-python3}" -m venv "$work"
"$work/bin/python" -m pip --disable-pip-version-check --quiet install uv
"$work/bin/uv" pip compile backend/pyproject.toml --universal --python-version 3.12 \
  --generate-hashes --no-annotate --custom-compile-command scripts/lock-dependencies.sh \
  --output-file packaging/requirements.txt --quiet "$@"
