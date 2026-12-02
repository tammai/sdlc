# ADR 0037: A lesson written to Claude Code's auto-memory is copied into knowledge/

- **Status:** Accepted, 2026-12-02. Supersedes [ADR 0036](0036-memory-lessons-go-to-the-repo.md).
- **Deciders:** Tâm Mai.

## Context

ADR 0036 denied a lesson written to Claude Code's auto-memory in a set-up project and sent the agent to
`sdlc:managing-knowledge`. A deny costs a turn, and the agent has to retry the write somewhere else. Sometimes it
drops the lesson instead. The memory write itself is harmless. The only problem is that the copy stays on one
machine and account.

## Decision

`hooks/memory_sync.py` (PostToolUse, Write, Edit and MultiEdit) lets the memory write go through and then copies it
into the repo. In a project with `.sdlc/` (advisory mode too), a memory file (`<config>/projects/<slug>/memory/*.md`)
goes to `knowledge/memory/<file>` as a knowledge doc (`type` is the memory's type, `tags: [memory]`). It is then
listed under `## Memory` in `knowledge/index.md`, with one line per file that later edits replace. The hook tells the
agent where the copy went, says to commit it, and suggests moving it to a better tier with `sdlc:managing-knowledge`.
A `user` memory (the user's own setup) and the `MEMORY.md` index aren't copied.

## Consequences

- Lessons reach the repo even when the agent follows the harness's memory instruction instead of the project's rule.
- The plugin now writes into `knowledge/`, which used to be only the user's and Learn's. The copies show in the diff
  and are reviewed with the work.
- A memory written through a shell command isn't seen, and a deleted memory leaves its copy behind: the hook reads
  the file tools' paths only.
- A `knowledge/` folder, doc or index that is a symlink, or that resolves outside the project, is left alone.
