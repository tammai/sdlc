# ADR 0046: The safety guards hold from install, in every mode

- **Status:** Accepted, 2026-12-22. Amends [ADR 0030](0030-modes-and-skips.md) (what advisory mode switches off).
- **Deciders:** Tâm Mai.

## Context

The 2026-12-22 audit ran the hooks in a repo with the plugin installed and nothing else:

- Before `/sdlc:setup` only the secrets-file read guard was active. `rm -rf /`, a force push to `main` and writing a
  real API key all passed: the rules that block them are templates setup copies into `.claude/hookify/`.
- In advisory mode no hookify rule ran at all, the same four included.
- Nothing refused a commit that added a `.env`.

These three protect against damage that can't be undone, not against skipping the process. The user decided
(profiles spec, 2026-12-22) that both planned profiles keep them on, and that the expert's profile replaces advisory
mode.

## Decision

1. **Four rules are guards, shipped with the plugin:** `sdlc-dangerous-rm`, `sdlc-force-push-main`,
   `sdlc-secret-values` and `sdlc-secret-values-bash`. The rule loader adds the plugin's own copy of each one the
   project has no rule file for, so they run before setup and in a repo that never runs it.
2. **A project's file of the same name stands in for the built-in**, enabled or not: setup's copy, a team's edited
   pattern, or a rule the user switched off. The user's file decides.
3. **Advisory mode runs the guards and nothing else from hookify.** Process and style rules stay off there.
4. **A commit that would add a secrets file is refused** (`hooks/secrets_commit.py`), in every mode and without
   `.sdlc/`: a `.env*` or `.dev.vars*` file (not `.example` or `.sample`) staged as new, or untracked and not ignored
   when the same command also stages. A file git already tracks passes. The way out is the user's own commit.

## Consequences

- A repo on advisory mode, and a repo that installed the plugin without setup, now get four blocks and one commit
  refusal they didn't have. The changelog says so.
- The commit check reads the command's text to know it is a commit, so a commit made inside a script isn't seen
  (`knowledge/gotchas/hooks-read-command-text.md`).
- Not done here: wider secret patterns and more destructive commands (profiles spec SH-03, SH-05), which need their
  false-positive rate measured first.
