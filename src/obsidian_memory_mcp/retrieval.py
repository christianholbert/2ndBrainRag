from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

from .config import index_file
from .indexer import tokenize


def load_index(path: Path | None = None) -> dict[str, Any]:
    target = path or index_file()
    if not target.exists():
        raise FileNotFoundError(f"Index not found: {target}. Run rebuild_index first.")
    return json.loads(target.read_text(encoding="utf-8"))


def search(index: dict[str, Any], query: str, limit: int = 8) -> list[dict[str, Any]]:
    query_terms = Counter(tokenize(query))
    if not query_terms:
        return []
    idf: dict[str, float] = index.get("idf", {})
    graph = index.get("graph", {})
    note_degree = index.get("note_degree", {})
    chunks = {chunk["id"]: chunk for chunk in index.get("chunks", [])}
    terms_by_chunk = index.get("chunk_terms", {})
    results: list[dict[str, Any]] = []
    query_norm = math.sqrt(sum((count * idf.get(term, 1.0)) ** 2 for term, count in query_terms.items())) or 1.0

    for chunk_id, counts in terms_by_chunk.items():
        score = 0.0
        chunk_norm = 0.0
        for term, count in counts.items():
            weight = count * idf.get(term, 1.0)
            chunk_norm += weight * weight
            if term in query_terms:
                score += weight * query_terms[term] * idf.get(term, 1.0)
        if score <= 0:
            continue
        chunk = chunks[chunk_id]
        normalized = score / ((math.sqrt(chunk_norm) or 1.0) * query_norm)
        graph_boost = min(0.12, 0.015 * note_degree.get(chunk["note_path"], 0))
        tag_boost = 0.05 if any(term in chunk.get("tags", []) for term in query_terms) else 0.0
        final_score = normalized + graph_boost + tag_boost
        results.append(
            {
                "score": round(final_score, 4),
                "note_path": chunk["note_path"],
                "title": chunk["title"],
                "heading": chunk["heading"],
                "text": chunk["text"],
                "tags": chunk["tags"],
                "links": chunk["links"],
                "neighbors": graph.get(chunk["note_path"], [])[:8],
            }
        )
    results.sort(key=lambda item: item["score"], reverse=True)
    return results[: max(1, min(limit, 25))]


def get_note(index: dict[str, Any], path_or_title: str) -> dict[str, Any] | None:
    needle = path_or_title.lower()
    for note in index.get("notes", []):
        if note["path"].lower() == needle or note["title"].lower() == needle or Path(note["path"]).stem.lower() == needle:
            return note
    return None


def suggest_links(
    index: dict[str, Any],
    *,
    subject: str,
    summary: str,
    details: str | None = None,
    limit: int = 8,
    exclude_paths: list[str] | None = None,
) -> list[dict[str, Any]]:
    query = " ".join(part for part in [subject, summary, details or ""] if part.strip())
    excluded = {path.lower() for path in exclude_paths or []}
    candidates = search(index, query, limit=max(limit * 3, 10))
    suggestions: list[dict[str, Any]] = []
    seen_paths: set[str] = set()
    notes_by_path = {note["path"]: note for note in index.get("notes", [])}

    for candidate in candidates:
        note_path = candidate["note_path"]
        note_path_key = note_path.lower()
        if note_path_key in seen_paths or note_path_key in excluded:
            continue
        seen_paths.add(note_path_key)
        note = notes_by_path.get(note_path, {})
        title = note.get("title") or candidate.get("title") or Path(note_path).stem
        suggestions.append(
            {
                "link": title,
                "note_path": note_path,
                "title": title,
                "score": candidate["score"],
                "heading": candidate["heading"],
                "reason": candidate["text"][:500],
                "tags": candidate.get("tags", []),
                "neighbors": candidate.get("neighbors", []),
            }
        )
        if len(suggestions) >= max(1, min(limit, 20)):
            break
    return suggestions
