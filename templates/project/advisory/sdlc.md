# sdlc (advisory mode)

This repo uses sdlc's skills and agents as aids only (`"mode": "advisory"` in `.sdlc/config.json`). The team's own workflow decides how work is defined, reviewed and shipped; sdlc's hooks, gates and guardrails stay silent here, except the secrets guard.

- Use a skill or agent when it helps or when asked: brainstorming, test-driven development, systematic debugging, a code, security or UI review agent, QA.
- Don't start sdlc's flow (no change file or state file) unless the user asks for it; `/sdlc:setup mode full` turns it on.
- Search file contents with `rg`, `git grep` or the `Grep` tool where the session has one, which skip git-ignored files such as `.env` and `.dev.vars`; never `grep -r`, `rg -uu`, `find … -exec cat` or `cat .*`, which print a local secrets file into the chat. To check that one exists, use `ls`, `stat`, `test -f` or `git check-ignore`. sdlc's secrets guard denies those reads (best effort).
- A rule, correction or lesson to keep goes into the repo (CLAUDE.md, a `.claude/rules/` file, or a `knowledge/` doc such as a runbook; `sdlc:managing-knowledge` picks which), never only into your own memory, which stays on one machine and account.
