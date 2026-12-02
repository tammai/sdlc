# ADR 0036: A lesson written to Claude Code's auto-memory is denied in a set-up project

- **Status:** Superseded by [ADR 0037](0037-memory-lessons-sync-to-knowledge.md), 2026-12-02.
- **Deciders:** Tâm Mai.

## Context

`CLAUDE.md`, the project rule (`templates/project/rules/sdlc.md`, the advisory one too) and `sdlc:managing-knowledge`
all say a lesson goes into the repo, never only into the agent's memory, which stays on one machine and account.
Agents kept saving lessons to Claude Code's auto-memory anyway and left the knowledge base untouched: Claude Code's own
system prompt tells the agent to save feedback and project facts there, and that outweighs one line of project text.

## Decision

`hooks/pretooluse.py` denies a Write, Edit or MultiEdit of a memory file (`<config>/projects/<slug>/memory/*.md`) when
the session's project has `.sdlc/`, in advisory mode too. The reason sends the agent to `sdlc:managing-knowledge`.
Two writes pass: a memory whose frontmatter says `type: user` (who the user is, their own setup: the one exception the
skill allows) and the `MEMORY.md` index. An edit is judged by the type the file has after it.

## Consequences

- Lessons land in `CLAUDE.md`, `.claude/rules/` or `knowledge/`, committed with the work.
- A memory written through a shell command, or by another agent's memory tool, isn't seen: the guard reads the file
  tools' paths, not command text ([text guards don't converge](../../knowledge/gotchas/text-guards-dont-converge.md)).
- The memory folder is recognized by its shape (`projects/<slug>/memory/`), not by the config folder, so a
  `CLAUDE_CONFIG_DIR` profile is covered.
