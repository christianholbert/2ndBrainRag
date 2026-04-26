# 2ndBrainRag

**2ndBrainRag is a local MCP server that turns an Obsidian-style Markdown vault into long-term, graph-aware memory for AI agents.**

Most AI conversations lose useful context when the context window fills up. Obsidian is already a strong human-editable memory system: notes are plain Markdown, links form a knowledge graph, and the vault stays on your machine. 2ndBrainRag connects those ideas to agents by indexing your vault, retrieving relevant memories on demand, and writing new durable memories back as atomic, subject-based notes.

The result is a practical local memory layer:

- your notes stay in plain Markdown
- your vault remains the source of truth
- agents retrieve only relevant chunks instead of reading the whole vault
- durable memories become subject-based notes with explicit links
- nightly rebuilds keep retrieval aligned with the current vault state

## Why This Exists

Long-term AI memory should not be one giant transcript. A useful memory system needs structure:

- **RAG** keeps large memory stores outside the model context window.
- **Obsidian-style links** create a navigable graph of related ideas.
- **Zettelkasten-inspired atomic notes** make memories granular enough for unexpected connections to emerge.
- **Suggested links before writes** helps agents grow the graph deliberately instead of creating isolated notes or noisy auto-links.

2ndBrainRag is designed around that workflow.

## How It Works

1. The indexer scans a Markdown vault.
2. Notes become graph nodes.
3. `[[wikilinks]]`, Markdown links, and tags become graph signals.
4. Notes are split into bounded chunks for retrieval.
5. The MCP server exposes tools for search, graph inspection, suggested links, and memory writes.
6. A nightly local automation can rebuild the index from the current vault.

The current retrieval backend is dependency-free and local. It uses TF-IDF-style scoring plus tag and graph boosts. That makes the project easy to run offline. The retrieval boundary is intentionally isolated so embedding/vector backends can be added later.

## Features

- Local stdio MCP server
- Dependency-free Python package
- Obsidian-compatible Markdown vault indexing
- Wiki-link and Markdown-link graph extraction
- Graph-aware memory search
- Subject-based atomic memory writes
- Suggested links before writing new memories
- Daily inbox capture for rough notes
- Dedicated subject index notes
- On-demand and nightly index rebuilds
- Codex/OpenAI skill instructions included

## Install

Clone the repo and install it locally:

```bash
git clone https://github.com/YOUR-USER/2ndBrainRag.git
cd 2ndBrainRag
python3 -m pip install -e .
```

## Quickstart

Choose where you want your vault to live and run:

```bash
obsidian-memory-init "$HOME/Documents/Obsidian/AI Memory Vault"
```

That command will:

- create the vault directory if it does not exist
- add starter Markdown notes for the memory system
- write local config to `~/.config/obsidian-memory-rag/config.json`
- build the first RAG index
- configure the MCP server to find the vault without hardcoded repo paths

On macOS, you can also set GUI app environment variables and install the nightly rebuild:

```bash
obsidian-memory-init "$HOME/Documents/Obsidian/AI Memory Vault" \
  --set-macos-env \
  --install-launchd
```

After that, the MCP server command is simply:

```bash
obsidian-memory-mcp
```

## Manual Environment Setup

If you prefer explicit environment variables, create a local env file from the example:

```bash
cp .env.example .env
```

Edit `.env` so it points at your vault:

```bash
OBSIDIAN_MEMORY_VAULT="/path/to/your/Obsidian/Vault"
OBSIDIAN_MEMORY_INDEX="$HOME/.local/share/obsidian-memory-rag"
```

`.env` is ignored by git. Do not commit your real vault path.

On macOS, GUI apps launched from Finder/Dock may not read your shell exports. You can set the same values in your user launch environment:

```bash
scripts/set_macos_env.sh "/path/to/your/Obsidian/Vault"
```

Restart apps that need to inherit those values.

## Environment Variables

2ndBrainRag uses environment variables instead of hardcoded local paths:

| Variable | Required | Purpose |
| --- | --- | --- |
| `OBSIDIAN_MEMORY_VAULT` | yes | Absolute path to your Markdown/Obsidian vault |
| `OBSIDIAN_MEMORY_INDEX` | no | Directory where `index.json` is written |
| `OBSIDIAN_MEMORY_MAX_INDEX_AGE_HOURS` | no | Stale-index threshold; defaults to `24` |
| `OBSIDIAN_MEMORY_AUTO_REBUILD` | no | Whether tools rebuild stale/missing indexes; defaults to `true` |

If `OBSIDIAN_MEMORY_INDEX` is omitted, the default is:

```text
~/.local/share/obsidian-memory-rag
```

## Build the Index

```bash
export OBSIDIAN_MEMORY_VAULT="/path/to/your/Obsidian/Vault"
export OBSIDIAN_MEMORY_INDEX="$HOME/.local/share/obsidian-memory-rag"
obsidian-memory-rebuild
```

Or without installing console scripts:

```bash
PYTHONPATH=src python3 -m obsidian_memory_mcp.indexer \
  --vault "$OBSIDIAN_MEMORY_VAULT" \
  --index-dir "$OBSIDIAN_MEMORY_INDEX"
```

## Run the MCP Server

If you used `obsidian-memory-init`, no environment variables are needed:

```bash
obsidian-memory-mcp
```

For explicit environment variable setup:

```bash
export OBSIDIAN_MEMORY_VAULT="/path/to/your/Obsidian/Vault"
export OBSIDIAN_MEMORY_INDEX="$HOME/.local/share/obsidian-memory-rag"
obsidian-memory-mcp
```

## MCP Client Config

If `obsidian-memory-mcp` is on your MCP client's `PATH`:

```json
{
  "mcpServers": {
    "obsidian-memory-rag": {
      "command": "obsidian-memory-mcp",
      "env": {
        "OBSIDIAN_MEMORY_VAULT": "/path/to/your/Obsidian/Vault",
        "OBSIDIAN_MEMORY_INDEX": "${HOME}/.local/share/obsidian-memory-rag"
      }
    }
  }
}
```

If you used `obsidian-memory-init`, the server can read `~/.config/obsidian-memory-rag/config.json`, so your MCP config can be minimal:

```json
{
  "mcpServers": {
    "obsidian-memory-rag": {
      "command": "obsidian-memory-mcp"
    }
  }
}
```

If you prefer to run directly from a clone:

```json
{
  "mcpServers": {
    "obsidian-memory-rag": {
      "command": "python3",
      "args": ["-m", "obsidian_memory_mcp"],
      "env": {
        "PYTHONPATH": "/path/to/2ndBrainRag/src",
        "OBSIDIAN_MEMORY_VAULT": "/path/to/your/Obsidian/Vault",
        "OBSIDIAN_MEMORY_INDEX": "${HOME}/.local/share/obsidian-memory-rag"
      }
    }
  }
}
```

Some MCP clients do not expand `${HOME}` inside JSON. If yours does not, use an absolute path in your local config. Do not commit that local config if it contains personal paths.

## MCP Tools

| Tool | Purpose |
| --- | --- |
| `search_memories` | Retrieve relevant memory chunks with graph context |
| `get_memory` | Read one indexed note by path, title, or filename stem |
| `graph_neighbors` | Inspect linked notes around a memory |
| `suggest_memory_links` | Find existing notes worth linking before writing a new memory |
| `reflect_on_conversation` | Wrap-up reflection tool for proposing or writing durable memories |
| `create_subject_memory` | Create an atomic durable note under a subject and update the subject index |
| `append_memory` | Append rough capture to `AI Memory Inbox/YYYY-MM-DD.md` |
| `create_memory_note` | Create a larger named structured note |
| `rebuild_index` | Rebuild the local RAG index |
| `index_status` | Inspect index freshness and size |

## Freshness Guarantee

The nightly rebuild is useful, but it is not the only freshness mechanism. The MCP server also checks index age before retrieval tools run.

By default:

- if the index is missing, it rebuilds on demand
- if the index is older than `24` hours, it rebuilds on demand
- `index_status` reports `age_hours`, `max_index_age_hours`, `stale`, and `auto_rebuild`

You can change the threshold:

```bash
export OBSIDIAN_MEMORY_MAX_INDEX_AGE_HOURS=12
```

Or disable on-demand rebuilds:

```bash
export OBSIDIAN_MEMORY_AUTO_REBUILD=false
```

The recommended setup is both:

- a nightly scheduled rebuild for routine maintenance
- on-demand stale-index rebuilds for reliability after sleep, travel, or missed scheduled runs

## Memory Write Workflow

For durable long-term memory, agents should use a Zettelkasten-inspired flow:

1. Identify one atomic memory worth preserving.
2. Choose the smallest useful subject, such as `User Preferences`, `AI Memory System`, or a specific project name.
3. Call `suggest_memory_links` using the subject, summary, and details.
4. Inspect suggestions and keep only defensible links.
5. Call `create_subject_memory` with the chosen links.
6. Rebuild immediately unless the user wants to defer indexing.

This writes notes like:

```text
AI Memory Notes/
  User Preferences/
    20260425123000 - User prefers direct technical feedback.md

AI Memory Subjects/
  User Preferences.md
```

Subject index notes are maps of content. The atomic memory notes are the actual long-term memory units.

## Conversation Wrap-Up Reflection

The server does not passively watch chats. An agent must intentionally call the memory tools.

The recommended wrap-up flow is:

1. Near the end of a substantial conversation, the agent asks: "Did we learn anything durable?"
2. If yes, it extracts 0-3 atomic candidate memories.
3. It calls `reflect_on_conversation` in `mode: "propose"`.
4. The server returns possible duplicates and suggested links for each candidate.
5. The agent either writes accepted memories with `create_subject_memory`, or calls `reflect_on_conversation` with `mode: "write"` after selecting accepted links.

This is deliberately a reflection step rather than hidden background monitoring. It keeps memory useful, auditable, and less likely to fill with noise.

Example proposal call:

```json
{
  "conversation_summary": "The user decided that durable AI memory should be subject-based and use suggested links before writing.",
  "candidate_memories": [
    {
      "subject": "AI Memory System",
      "summary": "Durable memories should be proposed at conversation wrap-up before being written.",
      "details": "The server cannot see hidden chat context, so the agent must provide candidate memories and use suggested links before committing them.",
      "memory_type": "decision",
      "importance": 5,
      "confidence": "high",
      "evidence": [
        "The user asked what kicks off saving memory and whether it should happen as a wrap-up command."
      ]
    }
  ],
  "mode": "propose"
}
```

## Nightly Rebuild on macOS

Install a LaunchAgent:

```bash
scripts/install_launchd.sh "/path/to/your/Obsidian/Vault"
```

Or during first setup:

```bash
obsidian-memory-init "/path/to/your/Obsidian/Vault" --install-launchd
```

If `OBSIDIAN_MEMORY_VAULT` is already set:

```bash
scripts/install_launchd.sh
```

By default, it rebuilds every evening at 9:00 PM and logs to:

```text
~/.local/share/obsidian-memory-rag/rebuild.log
~/.local/share/obsidian-memory-rag/rebuild.err
```

You can choose a different time:

```bash
scripts/install_launchd.sh "/path/to/your/Obsidian/Vault" 22 30
```

## Codex Skill

The repo includes a skill at:

```text
skills/obsidian-memory-rag/
```

The skill tells compatible agents when to retrieve memory, how to write durable subject-based notes, and how to use suggested links before creating new graph edges.

## Development

Run a basic compile check:

```bash
PYTHONPYCACHEPREFIX=/tmp/obsidian-memory-pyc PYTHONPATH=src python3 -m compileall src tests
```

Run the dependency-free validation path:

```bash
PYTHONPYCACHEPREFIX=/tmp/obsidian-memory-pyc PYTHONPATH=src python3 -c "from pathlib import Path; from obsidian_memory_mcp.indexer import build_index; from obsidian_memory_mcp.retrieval import search; idx=build_index(Path('sample_vault').resolve(), Path('/tmp/obsidian-memory-test-index')); assert search(idx, 'long term memory rag', 3); print('ok')"
```

If you have `pytest` installed:

```bash
PYTHONPATH=src pytest
```

## Privacy

2ndBrainRag is designed to run locally. Your vault path and index path should be configured through environment variables or local MCP client config, not committed to the repo.

The generated index contains note text from your vault. Treat the index directory as private data.

## Roadmap Ideas

- Optional embedding/vector backend
- Inbox distillation into atomic subject notes
- Link-quality review tools
- Orphan/lonely-note detection
- Stale next-step and open-question review
- Cross-vault support

## License

See [LICENSE](LICENSE).
