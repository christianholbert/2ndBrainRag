#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Usage: scripts/set_macos_env.sh /path/to/obsidian-vault [index-dir]" >&2
  exit 2
fi

VAULT_PATH="$1"
INDEX_DIR="${2:-$HOME/.local/share/obsidian-memory-rag}"

launchctl setenv OBSIDIAN_MEMORY_VAULT "$VAULT_PATH"
launchctl setenv OBSIDIAN_MEMORY_INDEX "$INDEX_DIR"

echo "Set OBSIDIAN_MEMORY_VAULT and OBSIDIAN_MEMORY_INDEX in the macOS user launch environment."
echo "Restart GUI apps that need to inherit these values."
