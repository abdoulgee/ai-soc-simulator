#!/usr/bin/env bash
# Build the installable Linux release from the last commit into dist/. See docs/releasing.md.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 022

if [ -n "$(git status --porcelain)" ]; then
  echo "Commit your changes first: the release is built from the last commit." >&2
  exit 1
fi

python="${PYTHON:-python3}"
version="$(sed -n 's/^version = "\(.*\)"$/\1/p' backend/pyproject.toml)"
name="ai-soc-simulator-$version-linux"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir "$work/source" "$work/$name"
git archive HEAD | tar -x -C "$work/source"

echo "Building the frontend ..."
(cd "$work/source/frontend" && npm ci --no-fund --no-audit && npm run build)

echo "Building the package ..."
bundle="$work/source/backend/app/bundle"
mkdir "$bundle"
cp -r "$work/source/frontend/dist" "$bundle/frontend"
cp -r "$work/source/backend/alembic" "$bundle/migrations"
"$python" -m venv "$work/venv"
"$work/venv/bin/python" -m pip --disable-pip-version-check --quiet wheel --no-deps \
  --wheel-dir "$work/$name" "$work/source/backend"

cd "$work/source"
cp packaging/{install.sh,uninstall.sh,ai-soc-simulator.desktop,requirements.txt} \
  frontend/public/icon.svg LICENSE CHANGELOG.md "$work/$name"
cp docs/install.md "$work/$name/INSTALL.md"
"$python" packaging/third_party_licenses.py frontend > "$work/$name/THIRD_PARTY_LICENSES.txt"
cd - >/dev/null

mkdir -p dist
tar -C "$work" --owner=0 --group=0 --sort=name -czf "dist/$name.tar.gz" "$name"
(cd dist && sha256sum "$name.tar.gz" > "$name.tar.gz.sha256")
echo "Built dist/$name.tar.gz"
