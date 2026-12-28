#!/usr/bin/env bash
# Install a built release into a temporary home, run it, and uninstall it again.
# Usage: scripts/test-release.sh dist/ai-soc-simulator-<version>-linux.tar.gz
set -euo pipefail
archive="$(readlink -f "$1")"
python="$(command -v "${PYTHON:-python3}")"
port="${SOCSIM_PORT:-18420}"

work="$(mktemp -d)"
app=
cleanup() { [ -z "$app" ] || kill "$app" 2>/dev/null || true; rm -rf "$work"; }
trap cleanup EXIT
# The space checks quoting. No setting or data of the real user is visible to the application.
home="$work/test home"
mkdir "$home"
clean=(env -i "HOME=$home" "PATH=/usr/bin:/bin" "PYTHON=$python"
  "SOCSIM_PORT=$port" "SOCSIM_SECRET_STORE=file")
command="$home/.local/bin/ai-soc-simulator"
data="$home/.local/share/ai-soc-simulator"
desktop="$home/.local/share/applications/ai-soc-simulator.desktop"

fetch() {
  "$python" -c 'import sys, urllib.request as r
print(r.build_opener(r.ProxyHandler({})).open(sys.argv[1], timeout=5).read().decode())' \
    "http://127.0.0.1:$port$1"
}

tar -xzf "$archive" -C "$work"
release=("$work"/ai-soc-simulator-*-linux)
cd /
"${clean[@]}" "${release[0]}/install.sh"
if command -v desktop-file-validate >/dev/null; then desktop-file-validate "$desktop"; fi

"${clean[@]}" "$command" 2>"$work/log" &
app=$!
for _ in $(seq 60); do
  if fetch /api/v1/health >/dev/null 2>&1; then break; fi
  kill -0 "$app" 2>/dev/null || break
  sleep 0.5
done
fetch /api/v1/health || { cat "$work/log" >&2; exit 1; }
fetch / | grep -q '<div id="root">'
fetch /api/v1/scenarios | grep -q '"id"'
[ -f "$data/socsim.db" ]

if "${clean[@]}" "${release[0]}/install.sh" 2>/dev/null; then
  echo "Upgrading a running application must fail." >&2
  exit 1
fi
kill "$app"
wait "$app" || true
app=
grep -q '"Application stopped"' "$work/log"

"${clean[@]}" "${release[0]}/install.sh" >/dev/null   # upgrade
installed=("$home"/.local/lib/ai-soc-simulator/*)
[ "${#installed[@]}" = 1 ]
"${clean[@]}" "$command" --version

"${clean[@]}" "${release[0]}/uninstall.sh"
[ ! -e "$home/.local/lib/ai-soc-simulator" ]
[ ! -e "$command" ] && [ ! -e "$desktop" ]
[ -f "$data/socsim.db" ]
echo "The release works."
