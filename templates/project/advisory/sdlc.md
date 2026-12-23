# sdlc (advisory mode, also called free-drive)

This repo uses sdlc's skills and agents as aids only (`"mode": "advisory"` in `.sdlc/config.json`). The team's own workflow decides how work is defined, reviewed and shipped; sdlc runs no flow and asks no question here. What stays on:

- The safety guards: destructive commands, secret values, a local secrets file read into chat or added to a commit.
- Before code, name the inputs the request doesn't (a damaged, malformed, empty or repeated value wherever the code reads a file, a record or outside data) and test each first. A hook adds this to each prompt.
- A commit that carries code is held until the project's test command (`commands.test` in `.sdlc/config.json`) was seen passing on that code: run it as its own command, then commit. One that touches a sensitive or migration area is held until one `sdlc:security-reviewer` ran since the last commit; show the user its findings, one round. A message starting `WIP` passes both and is logged. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/free_drive.py" summary` says what the gates did.

- Use a skill or agent when it helps or when asked: brainstorming, test-driven development, systematic debugging, a code, security or UI review agent, QA.
- Don't start sdlc's flow (no change file or state file) unless the user asks for it; `/sdlc:setup mode full` turns it on.
- Search file contents with `rg`, `git grep` or the `Grep` tool where the session has one, which skip git-ignored files such as `.env` and `.dev.vars`; never `grep -r`, `rg -uu`, `find … -exec cat` or `cat .*`, which print a local secrets file into the chat. To check that one exists, use `ls`, `stat`, `test -f` or `git check-ignore`. sdlc's secrets guard denies those reads (best effort).
- A rule, correction or lesson to keep goes into the repo (CLAUDE.md, a `.claude/rules/` file, or a `knowledge/` doc such as a runbook; `sdlc:managing-knowledge` picks which), never only into your own memory, which stays on one machine and account.
