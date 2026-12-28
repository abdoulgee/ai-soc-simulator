#!/usr/bin/env bash
# Remove the application installed by install.sh. Your exercises and settings are kept.
set -euo pipefail

root="$HOME/.local/lib/ai-soc-simulator"
command="$HOME/.local/bin/ai-soc-simulator"
share="${XDG_DATA_HOME:-$HOME/.local/share}"

if [ -d "$root" ] && pgrep -u "$(id -u)" -f "^$root/" >/dev/null; then
  echo "AI SOC Simulator is running. Stop it first." >&2
  exit 1
fi
if [[ "$(readlink "$command" || true)" == "$root/"* ]]; then
  rm -f "$command"
fi
rm -rf "$root"
rm -f "$share/applications/ai-soc-simulator.desktop" \
  "$share/icons/hicolor/scalable/apps/ai-soc-simulator.svg"

echo "AI SOC Simulator is removed."
data="${SOCSIM_DATA_DIR:-$share/ai-soc-simulator}"
if [ -d "$data" ]; then
  echo "Your exercises and settings are still in $data"
  echo "Delete that directory yourself if you no longer need them."
fi
