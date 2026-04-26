from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

MEMORY_TYPES = {
    "identity",
    "personal_context",
    "preference",
    "working_style",
    "correction",
    "project",
    "decision",
    "open_question",
    "next_step",
    "gap",
    "relationship",
    "other",
}

CONFIDENCE_LEVELS = {"low", "medium", "high"}
FILENAME_SAFE_RE = re.compile(r"[^A-Za-z0-9 _.-]+")


@dataclass(frozen=True)
class MemoryWriteResult:
    path: str
    title: str
    created: bool
    appended: bool
    text: str
    related_paths: list[str] | None = None


def validate_vault(vault_path: Path) -> Path:
    vault = vault_path.expanduser().resolve()
    if not vault.exists():
        raise FileNotFoundError(f"Vault path does not exist: {vault}")
    if not vault.is_dir():
        raise NotADirectoryError(f"Vault path is not a directory: {vault}")
    return vault


def normalize_tags(tags: list[str] | None, memory_type: str) -> list[str]:
    normalized = {"memory", "ai-memory", memory_type}
    for tag in tags or []:
        cleaned = re.sub(r"[^A-Za-z0-9_/-]+", "-", tag.strip().lstrip("#")).strip("-")
        if cleaned:
            normalized.add(cleaned.lower())
    return sorted(normalized)


def validate_memory_type(memory_type: str | None) -> str:
    candidate = (memory_type or "other").strip().lower()
    if candidate not in MEMORY_TYPES:
        return "other"
    return candidate


def validate_confidence(confidence: str | None) -> str:
    candidate = (confidence or "medium").strip().lower()
    if candidate not in CONFIDENCE_LEVELS:
        return "medium"
    return candidate


def format_tag_line(tags: list[str]) -> str:
    return " ".join(f"#{tag}" for tag in tags)


def format_links(links: list[str] | None) -> str:
    clean_links = [link.strip().strip("[]") for link in links or [] if link.strip()]
    if not clean_links:
        return "None"
    return ", ".join(f"[[{link}]]" for link in clean_links)


def format_list(items: list[str] | None) -> str:
    clean_items = [item.strip() for item in items or [] if item.strip()]
    if not clean_items:
        return "- None"
    return "\n".join(f"- {item}" for item in clean_items)


def safe_filename(title: str) -> str:
    cleaned = FILENAME_SAFE_RE.sub("", title).strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned[:120] or "Untitled Memory"


def truncate_words(text: str, limit: int) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= limit:
        return cleaned
    truncated = cleaned[:limit].rsplit(" ", 1)[0].strip()
    return truncated or cleaned[:limit].strip()


def ensure_inside_vault(vault: Path, target: Path) -> Path:
    resolved = target.resolve()
    resolved.relative_to(vault)
    return resolved


def build_memory_entry(
    *,
    summary: str,
    details: str | None = None,
    memory_type: str | None = None,
    importance: int | None = None,
    confidence: str | None = None,
    source: str | None = None,
    tags: list[str] | None = None,
    links: list[str] | None = None,
    evidence: list[str] | None = None,
    open_questions: list[str] | None = None,
    next_steps: list[str] | None = None,
) -> tuple[str, str]:
    now = datetime.now().astimezone()
    clean_type = validate_memory_type(memory_type)
    clean_confidence = validate_confidence(confidence)
    clean_importance = max(1, min(5, int(importance or 3)))
    clean_tags = normalize_tags(tags, clean_type)
    clean_summary = summary.strip()
    if not clean_summary:
        raise ValueError("summary is required")

    title = f"{now.strftime('%H:%M')} - {clean_summary[:80]}"
    lines = [
        f"## {title}",
        "",
        f"Type: {clean_type}",
        f"Importance: {clean_importance}/5",
        f"Confidence: {clean_confidence}",
        f"Source: {(source or 'conversation').strip()}",
        f"Links: {format_links(links)}",
        f"Tags: {format_tag_line(clean_tags)}",
        "",
        "### Memory",
        clean_summary,
    ]
    if details and details.strip():
        lines.extend(["", "### Details", details.strip()])
    lines.extend(["", "### Evidence", format_list(evidence)])
    lines.extend(["", "### Open Questions", format_list(open_questions)])
    lines.extend(["", "### Potential Next Steps", format_list(next_steps), ""])
    return title, "\n".join(lines)


def append_memory(
    vault_path: Path,
    *,
    summary: str,
    details: str | None = None,
    memory_type: str | None = None,
    importance: int | None = None,
    confidence: str | None = None,
    source: str | None = None,
    tags: list[str] | None = None,
    links: list[str] | None = None,
    evidence: list[str] | None = None,
    open_questions: list[str] | None = None,
    next_steps: list[str] | None = None,
    folder: str = "AI Memory Inbox",
) -> MemoryWriteResult:
    vault = validate_vault(vault_path)
    now = datetime.now().astimezone()
    target_dir = ensure_inside_vault(vault, vault / folder)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = ensure_inside_vault(vault, target_dir / f"{now.strftime('%Y-%m-%d')}.md")
    created = not target.exists()
    title, entry = build_memory_entry(
        summary=summary,
        details=details,
        memory_type=memory_type,
        importance=importance,
        confidence=confidence,
        source=source,
        tags=tags,
        links=links,
        evidence=evidence,
        open_questions=open_questions,
        next_steps=next_steps,
    )
    if created:
        header = f"# AI Memory Inbox - {now.strftime('%Y-%m-%d')}\n\n"
        target.write_text(header + entry, encoding="utf-8")
    else:
        with target.open("a", encoding="utf-8") as handle:
            handle.write("\n\n" + entry)
    return MemoryWriteResult(path=target.relative_to(vault).as_posix(), title=title, created=created, appended=not created, text=entry)


def create_memory_note(
    vault_path: Path,
    *,
    title: str,
    body: str,
    memory_type: str | None = None,
    confidence: str | None = None,
    importance: int | None = None,
    tags: list[str] | None = None,
    links: list[str] | None = None,
    folder: str = "AI Memory Notes",
    overwrite: bool = False,
) -> MemoryWriteResult:
    vault = validate_vault(vault_path)
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("title is required")
    if not body.strip():
        raise ValueError("body is required")

    clean_type = validate_memory_type(memory_type)
    clean_confidence = validate_confidence(confidence)
    clean_importance = max(1, min(5, int(importance or 3)))
    clean_tags = normalize_tags(tags, clean_type)
    target_dir = ensure_inside_vault(vault, vault / folder)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = ensure_inside_vault(vault, target_dir / f"{safe_filename(clean_title)}.md")
    created = not target.exists()
    if target.exists() and not overwrite:
        raise FileExistsError(f"Memory note already exists: {target.relative_to(vault).as_posix()}")

    now = datetime.now().astimezone().isoformat(timespec="seconds")
    text = "\n".join(
        [
            "---",
            f'type: "{clean_type}"',
            f'confidence: "{clean_confidence}"',
            f"importance: {clean_importance}",
            f'created: "{now}"',
            "---",
            "",
            f"# {clean_title}",
            "",
            body.strip(),
            "",
            f"Links: {format_links(links)}",
            f"Tags: {format_tag_line(clean_tags)}",
            "",
        ]
    )
    target.write_text(text, encoding="utf-8")
    return MemoryWriteResult(path=target.relative_to(vault).as_posix(), title=clean_title, created=created, appended=False, text=text)


def create_subject_memory(
    vault_path: Path,
    *,
    subject: str,
    summary: str,
    details: str | None = None,
    memory_type: str | None = None,
    confidence: str | None = None,
    importance: int | None = None,
    source: str | None = None,
    tags: list[str] | None = None,
    links: list[str] | None = None,
    evidence: list[str] | None = None,
    open_questions: list[str] | None = None,
    next_steps: list[str] | None = None,
    notes_folder: str = "AI Memory Notes",
    subjects_folder: str = "AI Memory Subjects",
) -> MemoryWriteResult:
    vault = validate_vault(vault_path)
    clean_subject = subject.strip()
    clean_summary = summary.strip()
    if not clean_subject:
        raise ValueError("subject is required")
    if not clean_summary:
        raise ValueError("summary is required")

    now = datetime.now().astimezone()
    clean_type = validate_memory_type(memory_type)
    clean_confidence = validate_confidence(confidence)
    clean_importance = max(1, min(5, int(importance or 3)))
    clean_tags = normalize_tags([*(tags or []), safe_filename(clean_subject)], clean_type)
    subject_file = safe_filename(clean_subject)
    note_file = f"{now.strftime('%Y%m%d%H%M%S')} - {safe_filename(truncate_words(clean_summary, 80))}.md"

    subject_dir = ensure_inside_vault(vault, vault / notes_folder / subject_file)
    subject_dir.mkdir(parents=True, exist_ok=True)
    note_path = ensure_inside_vault(vault, subject_dir / note_file)

    subjects_dir = ensure_inside_vault(vault, vault / subjects_folder)
    subjects_dir.mkdir(parents=True, exist_ok=True)
    subject_index = ensure_inside_vault(vault, subjects_dir / f"{subject_file}.md")

    explicit_links = [clean_subject, *(links or [])]
    created_at = now.isoformat(timespec="seconds")
    title = truncate_words(clean_summary, 100)
    text = "\n".join(
        [
            "---",
            f'subject: "{clean_subject}"',
            f'type: "{clean_type}"',
            f'confidence: "{clean_confidence}"',
            f"importance: {clean_importance}",
            f'created: "{created_at}"',
            f'source: "{(source or "conversation").strip()}"',
            "---",
            "",
            f"# {title}",
            "",
            f"Subject: [[{clean_subject}]]",
            f"Type: {clean_type}",
            f"Importance: {clean_importance}/5",
            f"Confidence: {clean_confidence}",
            f"Source: {(source or 'conversation').strip()}",
            f"Links: {format_links(explicit_links)}",
            f"Tags: {format_tag_line(clean_tags)}",
            "",
            "## Memory",
            clean_summary,
            "",
            "## Details",
            details.strip() if details and details.strip() else "None",
            "",
            "## Evidence",
            format_list(evidence),
            "",
            "## Open Questions",
            format_list(open_questions),
            "",
            "## Potential Next Steps",
            format_list(next_steps),
            "",
        ]
    )
    note_path.write_text(text, encoding="utf-8")

    note_rel = note_path.relative_to(vault).with_suffix("").as_posix()
    subject_rel = subject_index.relative_to(vault).as_posix()
    bullet = f"- [[{note_rel}|{title}]]"
    if subject_index.exists():
        current = subject_index.read_text(encoding="utf-8")
        if bullet not in current:
            if "## Notes" not in current:
                current = current.rstrip() + "\n\n## Notes\n"
            current = current.rstrip() + "\n" + bullet + "\n"
            subject_index.write_text(current, encoding="utf-8")
    else:
        subject_index.write_text(
            "\n".join(
                [
                    f"# {clean_subject}",
                    "",
                    "Subject index for AI memory notes. Use this note as a map of content, not as the only place durable facts live.",
                    "",
                    "## Notes",
                    bullet,
                    "",
                ]
            ),
            encoding="utf-8",
        )

    return MemoryWriteResult(
        path=note_path.relative_to(vault).as_posix(),
        title=title,
        created=True,
        appended=False,
        text=text,
        related_paths=[subject_rel],
    )


def result_payload(result: MemoryWriteResult, rebuilt: dict[str, Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "path": result.path,
        "title": result.title,
        "created": result.created,
        "appended": result.appended,
        "text": result.text,
    }
    if result.related_paths:
        payload["related_paths"] = result.related_paths
    if rebuilt is not None:
        payload["rebuilt_index"] = rebuilt
    return payload
