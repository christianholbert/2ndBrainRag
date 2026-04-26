#!/usr/bin/env bash
set -euo pipefail

if [ -z "${OBSIDIAN_MEMORY_VAULT:-}" ]; then
  echo "Set OBSIDIAN_MEMORY_VAULT=/path/to/vault before running this script." >&2
  exit 2
fi

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHONPATH="$PROJECT_DIR/src" python3 -m obsidian_memory_mcp.indexer --vault "$OBSIDIAN_MEMORY_VAULT" --index-dir "${OBSIDIAN_MEMORY_INDEX:-$HOME/.local/share/obsidian-memory-rag}"
