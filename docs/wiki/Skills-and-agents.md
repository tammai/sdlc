# Skills and agents

## Skills (`sdlc:` namespace)

| Group | Skills |
|---|---|
| Conductor | `orchestrator` |
| Set up | `setting-up-projects` (setup, upgrade, eject; its `references/trimming-context.md` backs `/sdlc:context-diet`) |
| Define | `brainstorming` (the interview on L, unless a written spec settles the design), `project-constitution` |
| Build | `test-driven-development`, `systematic-debugging` |
| Check | `verification-before-completion` (the review entry points are Review, `/sdlc:review-pr` and `/sdlc:code-review`) |
| Ship and learn | `managing-knowledge` (with the CLAUDE.md quality check that was `claude-md-improver`), `hookify` (with the rule syntax that was `writing-hook-rules`), `todo` |
| Orchestrator references (read when the flow needs them, not skills) | `using-git-worktrees.md`, `dispatching-parallel-agents.md`, `receiving-code-review.md`, `finishing-a-development-branch.md` |

## Subagents

| Agent | Used for |
|---|---|
| `code-explorer` | Brownfield setup's audit: trace existing code |
| `code-health-auditor` | `/sdlc:code-health`: one lane of the codebase (code, tests, CI or knowledge), one agent per chunk, read-only; findings with `path:line`, cost, action, effort and confidence |
| `code-reviewer` | Review: the code review on L, from round 2 on S and M, and outside Claude Code (round 1 on S and M uses the built-in `/code-review`), one full depth with the shared reviewer brief; `/sdlc:review-pr` always; the security review with the security-only brief |
| `ui-reviewer` | Review and `/sdlc:review-pr`, when the diff touches UI files: design-system conformance, AI-slop styling, states, accessibility; screenshots on request |
| `qa-tester` | On request: runs the feature as a user would, without reading the code |
| `analyst`, `builder`, `releaser` | Team mode (config `team`): Define, Build and Ship of an M or L feature, each a fresh agent the orchestrator coordinates, held to its role by the role guard |
| `pr-test-analyzer`, `silent-failure-hunter` | `/sdlc:review-pr`, chosen by the diff |
| `sdlc-extras:comment-analyzer`, `sdlc-extras:type-design-analyzer`, `sdlc-extras:code-simplifier` | `/sdlc:review-pr`, chosen by the diff, when the `sdlc-extras` plugin is installed (skipped, and said so, otherwise) |
| `sdlc-extras:feature-reviewer` | Not dispatched by sdlc's phases; available to call by name when `sdlc-extras` is installed |
| `sdlc-extras:conversation-analyzer` | `/sdlc:hookify`, when you point it at an earlier session's transcript file: find behaviors worth preventing with hooks (the session scans its own conversation itself) |
