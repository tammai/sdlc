---
type: gotcha
title: Hooks that judge a Bash command by its text
description: Commit review needs `git commit` in the visible command; parsing agent-written chains for the budget breaks on ordinary spellings; a hookify regex also reads quoted text.
tags: [hooks, claude-code]
updated: 2026-12-23
---

# Hooks that judge a Bash command by its text

## Symptom
- Moving Ship's commit into `scripts/ship.py` would have skipped the commit security review entirely: the commit happens, but no review runs.
- `sdlc-force-push-main` blocked `python3 -c "…'git push -q origin main
rm -f a'…"`: no push ran, the text was a string literal (2026-11-17, from a product-rebuild session).
- Review's budget hook refused the documented one-call Ship (`ship.py … && git commit -F …`) in the 2.0 evals, costing a turn each time.

## Cause
- The commit review (the security-guidance plugin's since ADR 0041; sdlc's vendored copy did the same) decides by matching `git commit` in the Bash call's `command`, then reads the SHA from its output; a commit made inside a script never matches.
- `hooks/prove_budget.py` parses the command to decide what to time out, and refuses what it can't parse. Agents write ordinary chains it can't: a backtick in a commit message, a leading `cd`, a trailing `| tail`. Over 16 live runs about 9% were refused for their form; replay real commands from a run's transcript before and after a change to it (ADR 0043).

## Fix
- Keep `git commit` in the command the agent runs; a script may prepare everything before it (`ship.py`, then `&& git commit -F .sdlc/.work/commit-msg.txt`). Ship commits `Status: done` with the change in that same call.
- A guard that must hold (the workbench's read-only repos: "sdlc never writes to a repo marked read-only") can't
  rest on reading command text: five review rounds each found new shell forms past `role_guard.py`'s lexer. Keep the
  text guard as the first, best-effort line and back it with state: `hooks/read_only_watch.py` compares each
  read-only repo with its first look after every writing call and at Stop, and a push URL that points nowhere stops
  pushes structurally.
- What a guard compares against must sit where the agent can't simply rewrite it. An in-repo baseline was deleted and
  then silently re-taken, and an `--accept` command was quote-spelled around. Both were fixed by moving the baseline to
  the plugin's data folder with a marker in the repo (either one gone is a standing difference) and by making accept
  the user's own prompt (UserPromptSubmit). A path escaped with `\` must be read both ways, as a Windows separator and
  as a shell escape; reading it only one way let `manifest\.json` or `C:\…\specs` through.
- Don't widen a command parser to fit what agents type: move the work out of the guarded state instead (a reviewed change advances to Stage 4 when it writes `## Review`, so Ship runs outside Review's budget), and take free text out of the command (`ship.py` reads the commit subject from the change file).
- A hookify rule is one regex over the whole `command`, quotes included. `sdlc-force-push-main` reads one segment at a time (it
  stops at `;`, `&`, `|` and a newline), but a `
` typed inside quotes is a backslash and an `n`, not a newline. Don't
  scrub quoted text to fix that: `bash -c "git push -f origin main"` is a real force push. A false block costs a
  reworded command (or the code in a file instead of `-c`); a missed one rewrites `main`.
- Before a new text guard ships, run its pattern over real session history and read each match by its shape (the
  variable name, the first word of the line, whether a heredoc had started), never its value. A pattern on the words
  alone (`drop table`, `delete`) matched 110 of 121,889 commands, mostly SQL and prose inside a heredoc, a commit
  message or a grep; the same words required at a command position (line start or after `;`, `&`, `|`, `(`, then
  optional `NAME=value`, `sudo`, `npx`) matched 29, each a real delete. A backtick as a position brought back 10 lines
  of Markdown prose. Numbers: `docs/audits/2026-12-23-guard-false-positives.md`.
- An action the user usually wants but can't undo gets `action: ask`, not `block` (ADR 0048): each of those 29 was
  wanted work.
- When the words fire too often to ask on (`rm -r` of a named folder: once in 400 commands), judge what the command
  would remove, not the command: can git give the file back, and did this session write it (`hooks/work_loss.py`,
  ADR 0049). The agent's own clean-up then passes without a pattern for it.
- A pattern over added code lines needs the same measurement as one over commands: `scripts/security_signals.py`'s
  first route pattern matched `e.get(` and `r.get(`, a dictionary read, on 13 commits of this repo; a route now
  needs a path string starting with `/` (3.35.0).

**A PreToolUse gate judges the tree before the command runs.** `printf … >> src.js && git add src.js && git commit` passed free-drive's commit gate with the tests failing (3.35.1 smoke D7): when the hook ran, nothing had changed yet. A gate on a commit holds a command that runs anything but `git` or `cd` before the commit, and asks for the commit as its own command, instead of guessing what the earlier part writes (`free_drive._writes_first`).
- 3.35.3: the budget hook now reads one more form, a `for NAME in <words>` loop of quick reads. It was added from a replay, not from a guess: every distinct Bash command of the smoke sessions run through the old and the new hook, and only loops of reads changed verdict. Do the same before the next form.
