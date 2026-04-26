from __future__ import annotations

import json
import os
from pathlib import Path


def default_config_dir() -> Path:
    return Path.home() / ".config" / "obsidian-memory-rag"


def default_config_file() -> Path:
    return default_config_dir() / "config.json"


def config_file_from_env() -> Path:
    raw_path = os.environ.get("OBSIDIAN_MEMORY_CONFIG")
    return Path(raw_path).expanduser().resolve() if raw_path else default_config_file()


def default_index_dir() -> Path:
    return Path.home() / ".local" / "share" / "obsidian-memory-rag"


def load_config() -> dict[str, object]:
    config_path = config_file_from_env()
    if not config_path.exists():
        return {}
    return json.loads(config_path.read_text(encoding="utf-8"))


def write_config(
    *,
    vault_path: Path,
    index_dir: Path | None = None,
    max_index_age_hours: float = 24.0,
    auto_rebuild: bool = True,
    config_path: Path | None = None,
) -> Path:
    target = config_path or config_file_from_env()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "vault_path": str(vault_path.expanduser().resolve()),
        "index_dir": str((index_dir or default_index_dir()).expanduser().resolve()),
        "max_index_age_hours": max_index_age_hours,
        "auto_rebuild": auto_rebuild,
    }
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return target


def vault_path_from_env() -> Path | None:
    raw = os.environ.get("OBSIDIAN_MEMORY_VAULT")
    if raw:
        return Path(raw).expanduser().resolve()
    config_value = load_config().get("vault_path")
    return Path(str(config_value)).expanduser().resolve() if config_value else None


def index_dir_from_env() -> Path:
    raw = os.environ.get("OBSIDIAN_MEMORY_INDEX")
    if raw:
        return Path(raw).expanduser().resolve()
    config_value = load_config().get("index_dir")
    return Path(str(config_value)).expanduser().resolve() if config_value else default_index_dir()


def index_file(index_dir: Path | None = None) -> Path:
    return (index_dir or index_dir_from_env()) / "index.json"


def auto_rebuild_enabled() -> bool:
    raw = os.environ.get("OBSIDIAN_MEMORY_AUTO_REBUILD")
    if raw is not None:
        return raw.strip().lower() not in {"0", "false", "no", "off"}
    config_value = load_config().get("auto_rebuild")
    return bool(config_value) if config_value is not None else True


def max_index_age_hours() -> float:
    raw = os.environ.get("OBSIDIAN_MEMORY_MAX_INDEX_AGE_HOURS")
    if raw:
        return max(0.0, float(raw))
    config_value = load_config().get("max_index_age_hours")
    return max(0.0, float(config_value)) if config_value is not None else 24.0
