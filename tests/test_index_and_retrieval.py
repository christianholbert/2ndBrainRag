from pathlib import Path

from obsidian_memory_mcp.config import write_config
from obsidian_memory_mcp.indexer import build_index
from obsidian_memory_mcp.memory_write import append_memory, create_memory_note, create_subject_memory
from obsidian_memory_mcp.retrieval import get_note, search, suggest_links
from obsidian_memory_mcp.server import index_age_hours, reflect_on_conversation


def test_build_and_search_sample_vault(tmp_path: Path) -> None:
    vault = Path(__file__).resolve().parents[1] / "sample_vault"
    index = build_index(vault, tmp_path)

    assert len(index["notes"]) == 2
    assert len(index["chunks"]) >= 2
    assert "AI Memory.md" in index["graph"]
    assert "RAG Design.md" in index["graph"]["AI Memory.md"]

    results = search(index, "long term memory context rag", limit=3)
    assert results
    assert results[0]["note_path"] in {"AI Memory.md", "RAG Design.md"}

    note = get_note(index, "AI Memory")
    assert note is not None
    assert note["title"] == "AI Memory"


def test_memory_writes_create_indexable_markdown(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "Welcome.md").write_text("# Welcome\n\nSeed note.\n", encoding="utf-8")

    appended = append_memory(
        vault,
        summary="The user prefers durable project memory focused on decisions, gaps, and next steps.",
        details="This should help future conversations avoid rediscovering prior context.",
        memory_type="preference",
        confidence="high",
        tags=["codex"],
        links=["User Preferences"],
        evidence=["User asked for a 2nd brain that helps future conversations recall past work."],
        next_steps=["Use append_memory for normal durable conversation context."],
    )
    assert appended.path.startswith("AI Memory Inbox/")
    assert (vault / appended.path).exists()

    note = create_memory_note(
        vault,
        title="User Preferences",
        body="The user wants future AI work to preserve useful long-term context.",
        memory_type="preference",
        confidence="high",
    )
    assert note.path == "AI Memory Notes/User Preferences.md"

    index = build_index(vault, tmp_path / "index")
    results = search(index, "durable project memory decisions gaps next steps", limit=5)
    assert any(result["note_path"] == appended.path for result in results)


def test_subject_memory_creates_atomic_note_and_subject_index(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()

    result = create_subject_memory(
        vault,
        subject="User Preferences",
        summary="The user prefers subject-based AI memory instead of conversation-based memory.",
        details="Subject organization should preserve durable context while allowing granular graph connections.",
        memory_type="preference",
        confidence="high",
        links=["AI Memory System"],
        evidence=["User said the 2nd brain should be subject based instead of conversation based."],
    )

    assert result.path.startswith("AI Memory Notes/User Preferences/")
    assert result.related_paths == ["AI Memory Subjects/User Preferences.md"]
    assert (vault / result.path).exists()
    assert (vault / "AI Memory Subjects/User Preferences.md").exists()

    index = build_index(vault, tmp_path / "index")
    results = search(index, "subject based instead of conversation based memory", limit=5)
    assert any(item["note_path"] == result.path for item in results)


def test_suggest_links_deduplicates_related_notes(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()
    create_subject_memory(
        vault,
        subject="AI Memory System",
        summary="The memory system should use suggested links before writing subject memories.",
        details="Suggested links keep the graph connected without blindly auto-linking unrelated notes.",
        memory_type="decision",
        confidence="high",
    )
    create_subject_memory(
        vault,
        subject="User Preferences",
        summary="The user prefers subject-based memory with useful graph connections.",
        details="Future memory writes should link to relevant existing notes.",
        memory_type="preference",
        confidence="high",
    )

    index = build_index(vault, tmp_path / "index")
    suggestions = suggest_links(
        index,
        subject="AI Memory System",
        summary="Models should inspect suggested links before creating a subject memory.",
        details="This helps Zettelkasten-style graph discovery.",
        limit=5,
    )

    assert suggestions
    assert len({item["note_path"] for item in suggestions}) == len(suggestions)
    assert any(item["link"] == "The user prefers subject-based memory with useful graph connections" for item in suggestions)


def test_config_file_can_store_vault_and_index_paths(tmp_path: Path, monkeypatch) -> None:
    vault = tmp_path / "vault"
    index_dir = tmp_path / "index"
    config_path = tmp_path / "config.json"
    vault.mkdir()

    monkeypatch.setenv("OBSIDIAN_MEMORY_CONFIG", str(config_path))
    monkeypatch.delenv("OBSIDIAN_MEMORY_VAULT", raising=False)
    monkeypatch.delenv("OBSIDIAN_MEMORY_INDEX", raising=False)

    write_config(vault_path=vault, index_dir=index_dir, config_path=config_path)

    from obsidian_memory_mcp.config import index_dir_from_env, vault_path_from_env

    assert vault_path_from_env() == vault.resolve()
    assert index_dir_from_env() == index_dir.resolve()


def test_index_age_hours_handles_missing_timestamp() -> None:
    assert index_age_hours({}) is None


def test_reflect_on_conversation_proposes_without_writing(tmp_path: Path, monkeypatch) -> None:
    vault = tmp_path / "vault"
    index_dir = tmp_path / "index"
    config_path = tmp_path / "config.json"
    vault.mkdir()
    (vault / "Welcome.md").write_text("# Welcome\n\nDurable memories should be linked.\n", encoding="utf-8")

    monkeypatch.setenv("OBSIDIAN_MEMORY_CONFIG", str(config_path))
    monkeypatch.delenv("OBSIDIAN_MEMORY_VAULT", raising=False)
    monkeypatch.delenv("OBSIDIAN_MEMORY_INDEX", raising=False)
    write_config(vault_path=vault, index_dir=index_dir, config_path=config_path)
    build_index(vault, index_dir)

    result = reflect_on_conversation(
        {
            "conversation_summary": "The user discussed memory reflection.",
            "candidate_memories": [
                {
                    "subject": "AI Memory System",
                    "summary": "Agents should reflect on durable memories at conversation wrap-up.",
                    "details": "The server needs candidate memories from the agent.",
                    "memory_type": "decision",
                    "confidence": "high",
                }
            ],
            "mode": "propose",
        }
    )

    assert result["candidate_count"] == 1
    assert result["written"] == []
    assert result["proposals"][0]["suggested_links"]
