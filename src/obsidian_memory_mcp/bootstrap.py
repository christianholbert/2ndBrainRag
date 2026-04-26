from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path

from .config import default_index_dir, write_config
from .indexer import build_index


def seed_vault(vault_path: Path) -> None:
    vault_path.mkdir(parents=True, exist_ok=True)
    subjects_dir = vault_path / "AI Memory Subjects"
    notes_dir = vault_path / "AI Memory Notes" / "AI Memory System"
    inbox_dir = vault_path / "AI Memory Inbox"
    subjects_dir.mkdir(parents=True, exist_ok=True)
    notes_dir.mkdir(parents=True, exist_ok=True)
    inbox_dir.mkdir(parents=True, exist_ok=True)

    welcome = vault_path / "Welcome.md"
    if not welcome.exists():
        welcome.write_text(
            "\n".join(
                [
                    "# Welcome",
                    "",
                    "This vault is ready for 2ndBrainRag.",
                    "",
                    "Durable agent memories should be written as atomic subject notes and connected with explicit links.",
                    "",
                    "Start with [[AI Memory System]].",
                    "",
                ]
            ),
            encoding="utf-8",
        )

    subject = subjects_dir / "AI Memory System.md"
    if not subject.exists():
        subject.write_text(
            "\n".join(
                [
                    "# AI Memory System",
                    "",
                    "Subject index for notes about this AI memory system.",
                    "",
                    "## Notes",
                    "",
                ]
            ),
            encoding="utf-8",
        )


def install_launchd(vault_path: Path, index_dir: Path, hour: int, minute: int) -> Path:
    if platform.system() != "Darwin":
        raise RuntimeError("LaunchAgent installation is only supported on macOS.")

    label = "local.obsidian-memory-rag.rebuild"
    plist = Path.home() / "Library" / "LaunchAgents" / f"{label}.plist"
    plist.parent.mkdir(parents=True, exist_ok=True)
    python = sys.executable
    payload = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>{label}</string>
  <key>ProgramArguments</key>
  <array>
    <string>{python}</string>
    <string>-m</string>
    <string>obsidian_memory_mcp.indexer</string>
    <string>--vault</string>
    <string>{vault_path}</string>
    <string>--index-dir</string>
    <string>{index_dir}</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>OBSIDIAN_MEMORY_VAULT</key>
    <string>{vault_path}</string>
    <key>OBSIDIAN_MEMORY_INDEX</key>
    <string>{index_dir}</string>
  </dict>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>{hour}</integer>
    <key>Minute</key>
    <integer>{minute}</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>{index_dir}/rebuild.log</string>
  <key>StandardErrorPath</key>
  <string>{index_dir}/rebuild.err</string>
</dict>
</plist>
"""
    plist.write_text(payload, encoding="utf-8")
    subprocess.run(["launchctl", "unload", str(plist)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    subprocess.run(["launchctl", "load", str(plist)], check=True)
    return plist


def set_macos_env(vault_path: Path, index_dir: Path) -> None:
    if platform.system() != "Darwin":
        raise RuntimeError("launchctl environment setup is only supported on macOS.")
    subprocess.run(["launchctl", "setenv", "OBSIDIAN_MEMORY_VAULT", str(vault_path)], check=True)
    subprocess.run(["launchctl", "setenv", "OBSIDIAN_MEMORY_INDEX", str(index_dir)], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize 2ndBrainRag for a local Markdown/Obsidian vault.")
    parser.add_argument("vault", type=Path, help="Directory to use as the vault. It will be created if needed.")
    parser.add_argument("--index-dir", type=Path, default=default_index_dir(), help="Directory for the local RAG index.")
    parser.add_argument("--max-index-age-hours", type=float, default=24.0, help="Auto-rebuild threshold used by the MCP server.")
    parser.add_argument("--no-auto-rebuild", action="store_true", help="Disable MCP server stale-index auto rebuilds.")
    parser.add_argument("--install-launchd", action="store_true", help="Install a macOS nightly rebuild LaunchAgent.")
    parser.add_argument("--set-macos-env", action="store_true", help="Set launchctl env vars for GUI-launched MCP clients on macOS.")
    parser.add_argument("--hour", type=int, default=21, help="LaunchAgent rebuild hour, 0-23.")
    parser.add_argument("--minute", type=int, default=0, help="LaunchAgent rebuild minute, 0-59.")
    args = parser.parse_args()

    vault = args.vault.expanduser().resolve()
    index_dir = args.index_dir.expanduser().resolve()
    seed_vault(vault)
    config_path = write_config(
        vault_path=vault,
        index_dir=index_dir,
        max_index_age_hours=args.max_index_age_hours,
        auto_rebuild=not args.no_auto_rebuild,
    )
    index = build_index(vault, index_dir)

    print(f"Vault: {vault}")
    print(f"Index: {index_dir}")
    print(f"Config: {config_path}")
    print(f"Indexed {len(index['notes'])} notes and {len(index['chunks'])} chunks.")

    if args.set_macos_env:
        set_macos_env(vault, index_dir)
        print("Set macOS launch environment variables.")
    if args.install_launchd:
        plist = install_launchd(vault, index_dir, args.hour, args.minute)
        print(f"Installed LaunchAgent: {plist}")

    print("\nMCP server command:")
    print("  obsidian-memory-mcp")


if __name__ == "__main__":
    main()
