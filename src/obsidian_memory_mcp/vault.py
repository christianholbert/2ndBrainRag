from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

WIKILINK_RE = re.compile(r"!?\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]")
MARKDOWN_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+\.md)(?:#[^)]+)?\)")
TAG_RE = re.compile(r"(?<!\w)#([A-Za-z0-9_/-]+)")


@dataclass(frozen=True)
class Note:
    path: str
    title: str
    text: str
    links: list[str]
    tags: list[str]
    mtime: float
    sha256: str


def iter_markdown_files(vault_path: Path) -> list[Path]:
    ignored_parts = {".git", ".obsidian", ".trash"}
    files: list[Path] = []
    for path in vault_path.rglob("*.md"):
        if ignored_parts.intersection(path.relative_to(vault_path).parts):
            continue
        files.append(path)
    return sorted(files)


def title_from_text(path: Path, text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return path.stem


def normalize_link(raw: str) -> str:
    raw = raw.strip()
    if raw.endswith(".md"):
        raw = raw[:-3]
    return raw.replace("\\", "/")


def extract_links(text: str) -> list[str]:
    links = [normalize_link(match.group(1)) for match in WIKILINK_RE.finditer(text)]
    links.extend(normalize_link(Path(match.group(1)).with_suffix("").as_posix()) for match in MARKDOWN_LINK_RE.finditer(text))
    return sorted(set(link for link in links if link))


def extract_tags(text: str) -> list[str]:
    return sorted(set(match.group(1) for match in TAG_RE.finditer(text)))


def load_notes(vault_path: Path) -> list[Note]:
    if not vault_path.exists():
        raise FileNotFoundError(f"Vault path does not exist: {vault_path}")
    notes: list[Note] = []
    for path in iter_markdown_files(vault_path):
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(vault_path).as_posix()
        digest = hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()
        notes.append(
            Note(
                path=rel,
                title=title_from_text(path, text),
                text=text,
                links=extract_links(text),
                tags=extract_tags(text),
                mtime=path.stat().st_mtime,
                sha256=digest,
            )
        )
    return notes
