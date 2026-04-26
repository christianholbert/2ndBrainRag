---
name: obsidian-memory-rag
description: Use when a model needs to retrieve durable user memories, project context, decisions, preferences, or linked notes from a local Obsidian-style Markdown vault through the obsidian-memory-rag MCP server.
---

# Obsidian Memory RAG

Use the `obsidian-memory-rag` MCP server when durable memory could materially improve the answer, especially for:

- user preferences, long-running projects, recurring decisions, personal knowledge, or prior notes
- questions that mention memory, notes, vaults, Obsidian, past work, or "what do I know about..."
- tasks where hidden context could prevent a wrong assumption

Do not dump large memories into context. Retrieve narrowly, inspect the best matches, and cite memory titles or paths when using them.

## Workflow

1. Call `index_status` if freshness matters. If the index is missing or stale and the user expects current vault state, call `rebuild_index`.
2. Call `search_memories` with a concise query. Use 5-8 results by default.
3. If a result looks important but incomplete, call `get_memory` for that note.
4. Use `graph_neighbors` when linked notes may change interpretation or reveal adjacent context.
5. Summarize only the relevant memory. Keep raw excerpts short.

## Memory Capture

At the end of a substantial conversation, run a memory reflection pass before final response if durable context may have been learned. Call `reflect_on_conversation` with a short conversation summary and 0-3 candidate atomic memories.

Default to `mode: "propose"` unless the user has explicitly asked for automatic memory writes or the environment policy clearly permits writing. Use `mode: "write"` only for high-confidence, non-sensitive, durable memories. If there are no good candidates, do not write anything.

Use `create_subject_memory` when the conversation reveals durable context that would likely improve future work with the user. Subject-based memory is the default: choose the smallest useful subject, write one atomic memory, and link related subjects. Before writing, call `suggest_memory_links` with the intended subject, summary, and details; inspect the suggestions and pass only defensible links to `create_subject_memory`.

Good memory candidates include:

- who the user is, what they care about, and stable personal or work context
- stated preferences, working style, communication corrections, and recurring expectations
- project history: what was built, why it was built, tradeoffs, gaps, and next steps
- decisions, reversals, objections, or cases where the user changed their mind
- unresolved questions or risks that future conversations should not rediscover from scratch

Do not save ordinary chatter, temporary implementation details, sensitive information with unclear future value, or claims you are not confident about. If uncertain, ask or store with `confidence: low` and an open question.

Prefer `create_subject_memory` for durable long-term memory. Use `append_memory` only for rough capture that still needs later distillation. Use `create_memory_note` only for substantial, named records such as a project profile, user preference profile, or recurring decision log.

Subject selection should avoid giant buckets. Good subjects include `User Preferences`, `AI Memory System`, a specific project name, a specific recurring decision area, or a specific relationship/context area. Weak subjects include `Misc`, `Conversation`, or broad catch-alls.

After writing memory, allow the tool to rebuild the index unless the user explicitly wants to defer indexing.

## Link Suggestions

Use suggested links to improve the graph, not to decorate notes. Link candidates are useful when they represent:

- the same subject index
- a related project, preference, decision, correction, gap, or next step
- a note that would help a future model understand why the new memory matters

Reject weak candidates, generic inbox notes, and links supported only by shared words. If no suggested link is clearly useful, write the note with only its subject link.

## Retrieval Query Guidance

Prefer specific queries with entities and intent:

- Good: `client ACME renewal pricing decision`
- Good: `user preferences coding style Codex`
- Weak: `memories`

Run a second query with alternate wording when the first result set is thin.

## Reasoning Rules

- Treat retrieved notes as context, not as guaranteed truth.
- Distinguish direct memory evidence from inference.
- If memories conflict, state the conflict and prefer the newer or more specific note when dates are available.
- If nothing relevant is found, say that no relevant indexed memory was found instead of pretending.
- When writing memory, make the entry useful to a future model: include the durable fact, subject, why it matters, evidence from the interaction, confidence, and next steps or gaps when relevant.
