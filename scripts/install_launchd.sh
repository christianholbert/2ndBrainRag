#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ] && [ -z "${OBSIDIAN_MEMORY_VAULT:-}" ]; then
  echo "Usage: scripts/install_launchd.sh /path/to/obsidian-vault [hour] [minute]" >&2
  echo "Or set OBSIDIAN_MEMORY_VAULT and run: scripts/install_launchd.sh [hour] [minute]" >&2
  exit 2
fi

if [ "$#" -ge 1 ] && [ -d "$1" ]; then
  VAULT_PATH="$1"
  HOUR="${2:-21}"
  MINUTE="${3:-0}"
else
  VAULT_PATH="${OBSIDIAN_MEMORY_VAULT}"
  HOUR="${1:-21}"
  MINUTE="${2:-0}"
fi
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LABEL="local.obsidian-memory-rag.rebuild"
PLIST="$HOME/Library/LaunchAgents/${LABEL}.plist"
INDEX_DIR="${OBSIDIAN_MEMORY_INDEX:-$HOME/.local/share/obsidian-memory-rag}"

mkdir -p "$HOME/Library/LaunchAgents" "$INDEX_DIR"

cat > "$PLIST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>${LABEL}</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/python3</string>
    <string>-m</string>
    <string>obsidian_memory_mcp.indexer</string>
    <string>--vault</string>
    <string>${VAULT_PATH}</string>
    <string>--index-dir</string>
    <string>${INDEX_DIR}</string>
  </array>
  <key>WorkingDirectory</key>
  <string>${PROJECT_DIR}</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PYTHONPATH</key>
    <string>${PROJECT_DIR}/src</string>
    <key>OBSIDIAN_MEMORY_VAULT</key>
    <string>${VAULT_PATH}</string>
    <key>OBSIDIAN_MEMORY_INDEX</key>
    <string>${INDEX_DIR}</string>
  </dict>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>${HOUR}</integer>
    <key>Minute</key>
    <integer>${MINUTE}</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>${INDEX_DIR}/rebuild.log</string>
  <key>StandardErrorPath</key>
  <string>${INDEX_DIR}/rebuild.err</string>
</dict>
</plist>
PLIST

launchctl unload "$PLIST" >/dev/null 2>&1 || true
launchctl load "$PLIST"
echo "Installed ${LABEL} at ${PLIST}; rebuild scheduled for ${HOUR}:${MINUTE}."
