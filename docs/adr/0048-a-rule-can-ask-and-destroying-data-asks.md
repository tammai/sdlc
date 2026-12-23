# ADR 0048: A rule can ask, and destroying data asks first

- **Status:** Accepted, 2026-12-23. Decision 5 is replaced by [ADR 0049](0049-old-uncommitted-work-asks-before-it-goes.md). Extends [ADR 0046](0046-guards-from-install-in-every-mode.md) (a fifth guard).
- **Deciders:** Tâm Mai.

## Context

The profiles spec (SH-05) wanted database drops, cloud deletes and the like stopped, and left open which should
block and which should ask. A hookify rule could only warn or block.

Measured on 121,889 distinct commands from real sessions
([report](../audits/2026-12-23-guard-false-positives.md)):

- A pattern on the words alone (`drop table`, `delete`) matched 110 commands, most of them SQL or prose inside a
  heredoc, a commit message or a grep.
- A pattern that needs the destroying program to be the command that runs matched 29, in 6 projects, none of them
  prose: 14 `wrangler` deletes, 7 `gcloud` deletes, 3 `gh repo delete`, 4 `docker` volume removals, 1 `FLUSHALL`.
- Each of those 29 was work the user wanted. A block would have refused all of them.

Claude Code takes `permissionDecision: "ask"` from a PreToolUse hook. Run live (2.1.355, headless): with nobody to
answer, the command did not run under `default`, `auto` and `bypassPermissions`.

## Decision

1. **A rule's `action` can be `ask`.** On a tool call the hook answers `ask` with the rule's message, and the user
   decides. A block that matches the same call wins; a warning rides along in the message. On Stop or a prompt,
   where nothing can wait for an answer, `ask` acts as `warn`.
2. **`sdlc-destructive-data` asks before a command that destroys data:** a database drop, truncate, flush or reset
   through a database client or a migration tool, and a cloud, cluster, repository or volume delete. It matches the
   program at a command position, never its name in text.
3. **It is the fifth guard from install**, in every mode. A project file of the same name stands in, as for the
   other four.
4. **In Codex, Cursor and Antigravity an asking rule denies.** Their adapters have no way, checked here, to hand a
   rule's question to the user.
5. **`git reset --hard` and `git clean` keep warning.** They discard local work, which the warning already says;
   SH-05's "ask first" for them stays open.

## Consequences

- An unattended run (headless, autopilot) can't destroy a database or a cloud resource: nobody answers, so the
  command doesn't run. A script that tears down its own test database must be run by the user or named in a
  project rule file that switches this one off.
- In an interactive session the cost is one answer, about once in 4,000 commands on the measured history.
- Seen in the 3.34.0 smoke test: an interactive session, in auto mode too, shows "Hook PreToolUse:Bash requires
  confirmation for this command" with the rule's message and a Yes/No choice. Not checked: whether an allow rule in
  the user's settings answers it for them.
- Not covered: a delete made inside a script or through an SDK, `rm -r` of a named folder (0.24% of commands,
  too common to ask on), a bare `git push --force` (never seen in the history).
