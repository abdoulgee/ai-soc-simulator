#!/usr/bin/env bash
# Install AI SOC Simulator for the current user. No root access is needed, and running it again
# upgrades the application. Override the interpreter with PYTHON=...
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

fail() { echo "$*" >&2; exit 1; }

[ "$(uname -s)" = Linux ] || fail "This release supports Linux only."
[ "$(id -u)" != 0 ] || fail "Run this as your normal user, not as root."

if [ -z "${PYTHON:-}" ]; then
  for candidate in python3 python3.14 python3.13 python3.12; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
      PYTHON="$candidate"
      break
    fi
  done
fi
[ -n "${PYTHON:-}" ] || fail "Python 3.12 or newer is required. See INSTALL.md."
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 12))' ||
  fail "$PYTHON is older than Python 3.12."
"$PYTHON" -c 'import ensurepip, venv' 2>/dev/null ||
  fail "The Python venv module is missing. On Debian and Ubuntu: sudo apt install python3-venv"

wheels=(ai_soc_simulator-*.whl)
[ -f "${wheels[0]}" ] || fail "The application package is missing. Extract the whole archive first."

root="$HOME/.local/lib/ai-soc-simulator"
command="$HOME/.local/bin/ai-soc-simulator"
applications="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
icons="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"

if [ -e "$command" ] && [[ "$(readlink "$command")" != "$root/"* ]]; then
  fail "$command exists and does not belong to this application. Move it away first."
fi
if [ -d "$root" ] && pgrep -u "$(id -u)" -f "^$root/" >/dev/null; then
  fail "AI SOC Simulator is running. Stop it first."
fi

mkdir -p "$root" "$(dirname "$command")" "$applications" "$icons"
# A new directory for every installation: if anything fails, the current version still works.
target="$(mktemp -d "$root/release-XXXXXX")"
trap 'rm -rf "$target"' EXIT
echo "Installing (this downloads the Python dependencies) ..."
"$PYTHON" -m venv "$target"
pip=("$target/bin/python" -m pip --disable-pip-version-check --quiet install)
"${pip[@]}" --require-hashes --only-binary :all: -r requirements.txt
"${pip[@]}" --no-deps --no-index "./${wheels[0]}"
version="$("$target/bin/ai-soc-simulator" --version)"

ln -sfn "$target/bin/ai-soc-simulator" "$command"
trap - EXIT
find "$root" -mindepth 1 -maxdepth 1 -name 'release-*' ! -path "$target" -exec rm -rf {} +

install -m 644 icon.svg "$icons/ai-soc-simulator.svg"
# Desktop entries need the full path, because ~/.local/bin may not be on the desktop's PATH.
# Quoting rules: https://specifications.freedesktop.org/desktop-entry-spec/latest/exec-variables.html
escaped="$(printf '%s' "$command" | sed -e 's/[\\"`$]/\\\\&/g' -e 's/%/%%/g')"
while IFS= read -r line; do
  printf '%s\n' "${line/@COMMAND@/"$escaped"}"
done < ai-soc-simulator.desktop > "$applications/ai-soc-simulator.desktop"

echo "$version is installed."
if [ "$(command -v ai-soc-simulator || true)" = "$command" ]; then
  echo "Start it with: ai-soc-simulator --open"
else
  echo "Start it with: $command --open"
fi
echo "Or choose AI SOC Simulator in your application menu."
