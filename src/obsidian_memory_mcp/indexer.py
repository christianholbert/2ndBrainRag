from __future__ import annotations

import argparse
import json
import math
import re
import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .config import index_dir_from_env, index_file, vault_path_from_env
from .vault import Note, load_notes

TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{1,}")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)


@dataclass(frozen=True)
class Chunk:
    id: str
    note_path: str
    title: str
    heading: str
    text: str
    tags: list[str]
    links: list[str]
    token_count: int


def tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_RE.finditer(text)]


def chunk_note(note: Note, max_tokens: int = 220, overlap: int = 40) -> list[Chunk]:
    lines = note.text.splitlines()
    chunks: list[Chunk] = []
    current_heading = note.title
    current: list[str] = []

    def flush() -> None:
        nonlocal current
        words = " ".join(current).strip()
        if not words:
            current = []
            return
        tokens = tokenize(words)
        start = 0
        part = 0
        while start < len(tokens):
            window_tokens = tokens[start : start + max_tokens]
            if not window_tokens:
                break
            # Preserve readable original text when chunk is short; token windows are used for long sections.
            text = words if len(tokens) <= max_tokens else " ".join(window_tokens)
            chunk_id = f"{note.path}#{len(chunks)}-{part}"
            chunks.append(
                Chunk(
                    id=chunk_id,
                    note_path=note.path,
                    title=note.title,
                    heading=current_heading,
                    text=text,
                    tags=note.tags,
                    links=note.links,
                    token_count=len(window_tokens),
                )
            )
            if len(tokens) <= max_tokens:
                break
            start += max_tokens - overlap
            part += 1
        current = []

    for line in lines:
        heading = HEADING_RE.match(line)
        if heading:
            flush()
            current_heading = heading.group(2).strip()
        current.append(line)
    flush()
    return chunks


def build_graph(notes: list[Note]) -> dict[str, list[str]]:
    title_to_paths: dict[str, list[str]] = defaultdict(list)
    stem_to_paths: dict[str, list[str]] = defaultdict(list)
    for note in notes:
        title_to_paths[note.title.lower()].append(note.path)
        stem_to_paths[Path(note.path).stem.lower()].append(note.path)

    graph: dict[str, set[str]] = {note.path: set() for note in notes}
    for note in notes:
        for link in note.links:
            key = Path(link).stem.lower()
            candidates = stem_to_paths.get(key) or title_to_paths.get(link.lower()) or []
            for target in candidates:
                if target != note.path:
                    graph[note.path].add(target)
                    graph[target].add(note.path)
    return {path: sorted(neighbors) for path, neighbors in graph.items()}


def build_index(vault_path: Path, index_dir: Path) -> dict[str, Any]:
    notes = load_notes(vault_path)
    chunks = [chunk for note in notes for chunk in chunk_note(note)]
    doc_freq: Counter[str] = Counter()
    chunk_terms: dict[str, Counter[str]] = {}
    for chunk in chunks:
        counts = Counter(tokenize(" ".join([chunk.title, chunk.heading, chunk.text, " ".join(chunk.tags)])))
        chunk_terms[chunk.id] = counts
        doc_freq.update(counts.keys())

    total_chunks = max(1, len(chunks))
    idf = {term: math.log((1 + total_chunks) / (1 + freq)) + 1 for term, freq in doc_freq.items()}
    graph = build_graph(notes)
    note_degree = {path: len(neighbors) for path, neighbors in graph.items()}

    data: dict[str, Any] = {
        "schema_version": 1,
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "vault_path": str(vault_path),
        "notes": [asdict(note) for note in notes],
        "chunks": [asdict(chunk) for chunk in chunks],
        "chunk_terms": {chunk_id: dict(counts) for chunk_id, counts in chunk_terms.items()},
        "idf": idf,
        "graph": graph,
        "note_degree": note_degree,
    }
    index_dir.mkdir(parents=True, exist_ok=True)
    index_file(index_dir).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description="Rebuild the Obsidian memory RAG index.")
    parser.add_argument("--vault", type=Path, default=vault_path_from_env(), help="Path to Obsidian vault")
    parser.add_argument("--index-dir", type=Path, default=index_dir_from_env(), help="Directory for index.json")
    args = parser.parse_args()
    if args.vault is None:
        raise SystemExit("Set OBSIDIAN_MEMORY_VAULT or pass --vault /path/to/vault")
    data = build_index(args.vault.expanduser().resolve(), args.index_dir.expanduser().resolve())
    print(f"Indexed {len(data['notes'])} notes and {len(data['chunks'])} chunks into {index_file(args.index_dir)}")


if __name__ == "__main__":
    main()
