from __future__ import annotations

import json
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import auto_rebuild_enabled, index_dir_from_env, index_file, max_index_age_hours, vault_path_from_env
from .indexer import build_index
from .memory_write import append_memory, create_memory_note, create_subject_memory, result_payload
from .retrieval import get_note, load_index, search, suggest_links

SERVER_INFO = {"name": "obsidian-memory-rag", "version": "0.1.0"}


TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_memories",
        "description": "Search the Obsidian memory RAG index for relevant notes and chunks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 25, "default": 8},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_memory",
        "description": "Read one indexed note by path, title, or filename stem.",
        "inputSchema": {
            "type": "object",
            "properties": {"path_or_title": {"type": "string"}},
            "required": ["path_or_title"],
        },
    },
    {
        "name": "graph_neighbors",
        "description": "Return graph neighbors for one indexed note path, title, or filename stem.",
        "inputSchema": {
            "type": "object",
            "properties": {"path_or_title": {"type": "string"}},
            "required": ["path_or_title"],
        },
    },
    {
        "name": "suggest_memory_links",
        "description": "Suggest existing Obsidian notes to link before writing a new subject memory.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "subject": {"type": "string", "description": "Subject for the prospective memory."},
                "summary": {"type": "string", "description": "Atomic memory summary that may be written."},
                "details": {"type": "string", "description": "Optional additional context for link discovery."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 8},
                "exclude_paths": {"type": "array", "items": {"type": "string"}, "description": "Indexed note paths to exclude from suggestions."},
            },
            "required": ["subject", "summary"],
        },
    },
    {
        "name": "reflect_on_conversation",
        "description": "Review candidate durable memories at conversation wrap-up, suggest links/duplicates, and optionally write accepted subject memories.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "conversation_summary": {
                    "type": "string",
                    "description": "Brief summary of the conversation being reflected on. The server cannot see the chat unless the agent provides this.",
                },
                "candidate_memories": {
                    "type": "array",
                    "description": "Atomic durable memory candidates extracted by the agent from the conversation.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "subject": {"type": "string"},
                            "summary": {"type": "string"},
                            "details": {"type": "string"},
                            "memory_type": {
                                "type": "string",
                                "enum": [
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
                                ],
                                "default": "other",
                            },
                            "importance": {"type": "integer", "minimum": 1, "maximum": 5, "default": 3},
                            "confidence": {"type": "string", "enum": ["low", "medium", "high"], "default": "medium"},
                            "source": {"type": "string", "default": "conversation reflection"},
                            "tags": {"type": "array", "items": {"type": "string"}},
                            "links": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Accepted links to write if mode is write. Suggested links are returned separately.",
                            },
                            "evidence": {"type": "array", "items": {"type": "string"}},
                            "open_questions": {"type": "array", "items": {"type": "string"}},
                            "next_steps": {"type": "array", "items": {"type": "string"}},
                        },
                        "required": ["subject", "summary"],
                    },
                },
                "mode": {"type": "string", "enum": ["propose", "write"], "default": "propose"},
                "suggested_link_limit": {"type": "integer", "minimum": 1, "maximum": 10, "default": 5},
                "duplicate_limit": {"type": "integer", "minimum": 1, "maximum": 10, "default": 3},
                "rebuild": {"type": "boolean", "default": True},
            },
            "required": ["conversation_summary", "candidate_memories"],
        },
    },
    {
        "name": "rebuild_index",
        "description": "Rebuild the local RAG index from the configured Obsidian vault.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "vault_path": {"type": "string", "description": "Optional vault path. Defaults to OBSIDIAN_MEMORY_VAULT."},
                "index_dir": {"type": "string", "description": "Optional index directory. Defaults to OBSIDIAN_MEMORY_INDEX."},
            },
        },
    },
    {
        "name": "append_memory",
        "description": "Append a structured durable memory entry to the AI Memory Inbox inside the Obsidian vault. Prefer create_subject_memory for long-term subject-based memory.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "summary": {"type": "string", "description": "Concise durable memory to preserve."},
                "details": {"type": "string", "description": "Optional context explaining why this matters."},
                "memory_type": {
                    "type": "string",
                    "enum": [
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
                    ],
                    "default": "other",
                },
                "importance": {"type": "integer", "minimum": 1, "maximum": 5, "default": 3},
                "confidence": {"type": "string", "enum": ["low", "medium", "high"], "default": "medium"},
                "source": {"type": "string", "default": "conversation"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "links": {"type": "array", "items": {"type": "string"}, "description": "Obsidian note names to link, without brackets."},
                "evidence": {"type": "array", "items": {"type": "string"}},
                "open_questions": {"type": "array", "items": {"type": "string"}},
                "next_steps": {"type": "array", "items": {"type": "string"}},
                "folder": {"type": "string", "default": "AI Memory Inbox"},
                "rebuild": {"type": "boolean", "default": True},
            },
            "required": ["summary"],
        },
    },
    {
        "name": "create_subject_memory",
        "description": "Create an atomic durable memory note under a subject and update that subject's index note.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "subject": {"type": "string", "description": "The durable topic this memory belongs to, such as User Preferences, AI Memory System, or a project name."},
                "summary": {"type": "string", "description": "One atomic durable memory fact or insight."},
                "details": {"type": "string", "description": "Optional context explaining why this matters."},
                "memory_type": {
                    "type": "string",
                    "enum": [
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
                    ],
                    "default": "other",
                },
                "importance": {"type": "integer", "minimum": 1, "maximum": 5, "default": 3},
                "confidence": {"type": "string", "enum": ["low", "medium", "high"], "default": "medium"},
                "source": {"type": "string", "default": "conversation"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "links": {"type": "array", "items": {"type": "string"}, "description": "Other Obsidian note names to link, without brackets."},
                "evidence": {"type": "array", "items": {"type": "string"}},
                "open_questions": {"type": "array", "items": {"type": "string"}},
                "next_steps": {"type": "array", "items": {"type": "string"}},
                "notes_folder": {"type": "string", "default": "AI Memory Notes"},
                "subjects_folder": {"type": "string", "default": "AI Memory Subjects"},
                "rebuild": {"type": "boolean", "default": True},
            },
            "required": ["subject", "summary"],
        },
    },
    {
        "name": "create_memory_note",
        "description": "Create a dedicated structured memory note for larger user, project, decision, or preference records.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "body": {"type": "string"},
                "memory_type": {
                    "type": "string",
                    "enum": [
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
                    ],
                    "default": "other",
                },
                "importance": {"type": "integer", "minimum": 1, "maximum": 5, "default": 3},
                "confidence": {"type": "string", "enum": ["low", "medium", "high"], "default": "medium"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "links": {"type": "array", "items": {"type": "string"}, "description": "Obsidian note names to link, without brackets."},
                "folder": {"type": "string", "default": "AI Memory Notes"},
                "overwrite": {"type": "boolean", "default": False},
                "rebuild": {"type": "boolean", "default": True},
            },
            "required": ["title", "body"],
        },
    },
    {
        "name": "index_status",
        "description": "Report whether the local RAG index exists and what it contains.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def text_result(payload: Any) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}]}


def configured_vault() -> Path:
    vault = vault_path_from_env()
    if vault is None:
        raise ValueError("Set OBSIDIAN_MEMORY_VAULT before using memory write tools.")
    return vault


def rebuild_payload(vault: Path, index_dir: Path) -> dict[str, Any]:
    index = build_index(vault, index_dir)
    return {"indexed_notes": len(index["notes"]), "indexed_chunks": len(index["chunks"]), "index_file": str(index_file(index_dir))}


def parse_built_at(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def index_age_hours(index: dict[str, Any]) -> float | None:
    built_at = parse_built_at(index.get("built_at"))
    if built_at is None:
        return None
    return max(0.0, (datetime.now(timezone.utc) - built_at).total_seconds() / 3600)


def load_fresh_index() -> dict[str, Any]:
    target = index_file()
    vault = vault_path_from_env()
    should_rebuild = False
    index: dict[str, Any] | None = None

    if target.exists():
        index = load_index(target)
        age = index_age_hours(index)
        should_rebuild = age is None or age > max_index_age_hours()
    else:
        should_rebuild = True

    if should_rebuild and auto_rebuild_enabled():
        if vault is None:
            if index is not None:
                return index
            raise FileNotFoundError(f"Index not found: {target}. Set OBSIDIAN_MEMORY_VAULT or run rebuild_index.")
        index = build_index(vault, index_dir_from_env())
    elif index is None:
        index = load_index(target)
    return index


def reflect_on_conversation(arguments: dict[str, Any]) -> dict[str, Any]:
    index = load_fresh_index()
    mode = arguments.get("mode", "propose")
    candidates = arguments.get("candidate_memories", [])
    suggested_link_limit = int(arguments.get("suggested_link_limit", 5))
    duplicate_limit = int(arguments.get("duplicate_limit", 3))
    proposals: list[dict[str, Any]] = []
    written: list[dict[str, Any]] = []

    for candidate in candidates:
        subject = candidate["subject"]
        summary = candidate["summary"]
        details = candidate.get("details")
        query = " ".join(part for part in [subject, summary, details or ""] if part.strip())
        duplicates = search(index, query, duplicate_limit)
        links = suggest_links(
            index,
            subject=subject,
            summary=summary,
            details=details,
            limit=suggested_link_limit,
        )
        proposal = {
            "subject": subject,
            "summary": summary,
            "details": details,
            "memory_type": candidate.get("memory_type", "other"),
            "importance": candidate.get("importance", 3),
            "confidence": candidate.get("confidence", "medium"),
            "accepted_links": candidate.get("links", []),
            "suggested_links": links,
            "possible_duplicates": duplicates,
            "recommended_action": "review",
        }
        if duplicates and duplicates[0].get("score", 0) >= 0.72:
            proposal["recommended_action"] = "skip_or_merge_possible_duplicate"
        elif candidate.get("confidence", "medium") == "low":
            proposal["recommended_action"] = "review_low_confidence"
        else:
            proposal["recommended_action"] = "write_if_still_relevant"
        proposals.append(proposal)

        if mode == "write":
            vault = configured_vault()
            result = create_subject_memory(
                vault,
                subject=subject,
                summary=summary,
                details=details,
                memory_type=candidate.get("memory_type"),
                importance=candidate.get("importance"),
                confidence=candidate.get("confidence"),
                source=candidate.get("source", "conversation reflection"),
                tags=candidate.get("tags"),
                links=candidate.get("links"),
                evidence=candidate.get("evidence"),
                open_questions=candidate.get("open_questions"),
                next_steps=candidate.get("next_steps"),
            )
            written.append(result_payload(result))

    rebuilt = None
    if mode == "write" and written and arguments.get("rebuild", True):
        vault = configured_vault()
        rebuilt = rebuild_payload(vault, index_dir_from_env())

    return {
        "mode": mode,
        "conversation_summary": arguments["conversation_summary"],
        "candidate_count": len(candidates),
        "proposals": proposals,
        "written": written,
        "rebuilt_index": rebuilt,
        "note": "The server cannot infer memories from a hidden chat transcript; the agent must provide candidate_memories.",
    }


def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "search_memories":
        index = load_fresh_index()
        return text_result(search(index, arguments["query"], int(arguments.get("limit", 8))))
    if name == "get_memory":
        index = load_fresh_index()
        note = get_note(index, arguments["path_or_title"])
        if note is None:
            return text_result({"error": "memory_not_found", "path_or_title": arguments["path_or_title"]})
        return text_result(note)
    if name == "graph_neighbors":
        index = load_fresh_index()
        note = get_note(index, arguments["path_or_title"])
        if note is None:
            return text_result({"error": "memory_not_found", "path_or_title": arguments["path_or_title"]})
        return text_result({"note": note["path"], "neighbors": index.get("graph", {}).get(note["path"], [])})
    if name == "suggest_memory_links":
        index = load_fresh_index()
        return text_result(
            suggest_links(
                index,
                subject=arguments["subject"],
                summary=arguments["summary"],
                details=arguments.get("details"),
                limit=int(arguments.get("limit", 8)),
                exclude_paths=arguments.get("exclude_paths"),
            )
        )
    if name == "reflect_on_conversation":
        return text_result(reflect_on_conversation(arguments))
    if name == "rebuild_index":
        vault = Path(arguments["vault_path"]).expanduser().resolve() if arguments.get("vault_path") else vault_path_from_env()
        if vault is None:
            return text_result({"error": "missing_vault", "message": "Set OBSIDIAN_MEMORY_VAULT or pass vault_path."})
        index_dir = Path(arguments["index_dir"]).expanduser().resolve() if arguments.get("index_dir") else index_dir_from_env()
        return text_result(rebuild_payload(vault, index_dir))
    if name == "append_memory":
        vault = configured_vault()
        result = append_memory(
            vault,
            summary=arguments["summary"],
            details=arguments.get("details"),
            memory_type=arguments.get("memory_type"),
            importance=arguments.get("importance"),
            confidence=arguments.get("confidence"),
            source=arguments.get("source"),
            tags=arguments.get("tags"),
            links=arguments.get("links"),
            evidence=arguments.get("evidence"),
            open_questions=arguments.get("open_questions"),
            next_steps=arguments.get("next_steps"),
            folder=arguments.get("folder", "AI Memory Inbox"),
        )
        rebuilt = rebuild_payload(vault, index_dir_from_env()) if arguments.get("rebuild", True) else None
        return text_result(result_payload(result, rebuilt))
    if name == "create_subject_memory":
        vault = configured_vault()
        result = create_subject_memory(
            vault,
            subject=arguments["subject"],
            summary=arguments["summary"],
            details=arguments.get("details"),
            memory_type=arguments.get("memory_type"),
            importance=arguments.get("importance"),
            confidence=arguments.get("confidence"),
            source=arguments.get("source"),
            tags=arguments.get("tags"),
            links=arguments.get("links"),
            evidence=arguments.get("evidence"),
            open_questions=arguments.get("open_questions"),
            next_steps=arguments.get("next_steps"),
            notes_folder=arguments.get("notes_folder", "AI Memory Notes"),
            subjects_folder=arguments.get("subjects_folder", "AI Memory Subjects"),
        )
        rebuilt = rebuild_payload(vault, index_dir_from_env()) if arguments.get("rebuild", True) else None
        return text_result(result_payload(result, rebuilt))
    if name == "create_memory_note":
        vault = configured_vault()
        result = create_memory_note(
            vault,
            title=arguments["title"],
            body=arguments["body"],
            memory_type=arguments.get("memory_type"),
            importance=arguments.get("importance"),
            confidence=arguments.get("confidence"),
            tags=arguments.get("tags"),
            links=arguments.get("links"),
            folder=arguments.get("folder", "AI Memory Notes"),
            overwrite=bool(arguments.get("overwrite", False)),
        )
        rebuilt = rebuild_payload(vault, index_dir_from_env()) if arguments.get("rebuild", True) else None
        return text_result(result_payload(result, rebuilt))
    if name == "index_status":
        target = index_file()
        if not target.exists():
            return text_result(
                {
                    "exists": False,
                    "index_file": str(target),
                    "auto_rebuild": auto_rebuild_enabled(),
                    "max_index_age_hours": max_index_age_hours(),
                    "stale": True,
                }
            )
        index = load_index(target)
        age = index_age_hours(index)
        stale = age is None or age > max_index_age_hours()
        return text_result(
            {
                "exists": True,
                "index_file": str(target),
                "built_at": index.get("built_at"),
                "age_hours": round(age, 2) if age is not None else None,
                "max_index_age_hours": max_index_age_hours(),
                "stale": stale,
                "auto_rebuild": auto_rebuild_enabled(),
                "vault_path": index.get("vault_path"),
                "notes": len(index.get("notes", [])),
                "chunks": len(index.get("chunks", [])),
            }
        )
    raise ValueError(f"Unknown tool: {name}")


def handle(request: dict[str, Any]) -> dict[str, Any] | None:
    request_id = request.get("id")
    method = request.get("method")
    try:
        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "protocolVersion": request.get("params", {}).get("protocolVersion", "2024-11-05"),
                    "capabilities": {"tools": {}},
                    "serverInfo": SERVER_INFO,
                },
            }
        if method == "notifications/initialized":
            return None
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
        if method == "tools/call":
            params = request.get("params", {})
            result = call_tool(params["name"], params.get("arguments", {}))
            return {"jsonrpc": "2.0", "id": request_id, "result": result}
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    except Exception as exc:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32000, "message": str(exc), "data": traceback.format_exc(limit=4)},
        }


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        response = handle(json.loads(line))
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
