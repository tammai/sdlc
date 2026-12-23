# ADR 0049: Deleting work from before the session asks first

- **Status:** Accepted, 2026-12-23. Closes what [ADR 0048](0048-a-rule-can-ask-and-destroying-data-asks.md) left
  open (its decision 5 and "not covered" list): the rest of SH-05 in the
  [profiles draft](../specs/drafts/profiles-guided-and-free-drive.md).
- **Deciders:** Tâm Mai ("build the profiles, guard slice first", 2026-12-23).

## Context

Three commands can lose a user's work for good: a recursive `rm` of a folder, `git reset --hard` (with
`checkout -- .` and `restore .`), and `git clean -f`. A fourth, `git push --force` with no branch named while on
main, rewrites shared history like the form that names main, which is blocked.

A rule on the words can't be built ([report](../audits/2026-12-23-guard-false-positives.md)): `rm -r` of a folder
that isn't temp or build output is 0.24% of 121,889 real commands, about one in 400, in 25 projects. Almost all of
it is the agent removing what it made itself. Blocking or asking on each would stop ordinary work.

What makes one of these commands a loss is a fact about the files, not the command: whether git can give them back,
and whether this session wrote them. Earlier guards converged only when they decided by such facts
(`knowledge/gotchas/text-guards-dont-converge.md`).

## Decision

1. **`hooks/work_loss.py` asks before a command that would remove work from before the session that git can't give
   back.** A file counts when it is changed or never committed, not ignored, and was last written before the
   session's first transcript timestamp.
   - `rm -r <folder>`: such a file below the folder. A folder that is a whole repo created before the session asks Under the temp folder such a repo passes, as a folder git doesn't hold does (3.35.1: a reviewer's scratch copy kept its old times and asked a guided user).
     too. Outside any repo, any file older than the session asks, except under a temp folder.
   - `git reset --hard`, `git checkout -- .`, `git restore .`: such a tracked file.
   - `git clean -f` (not a dry run): such an untracked file.
2. **What passes:** a file the session wrote, an ignored file, a committed and unchanged file, a folder named like
   a build output, a target behind a variable or a glob, a missing target.
3. **A force push that names no branch (or `HEAD`) is refused when the current branch is main or master**, with the
   reason the naming form gets.
4. **It runs from install and in every mode**, beside the five rule guards, and a matching block wins. Without a
   transcript timestamp nothing is asked. When git doesn't answer inside the hook's budget it asks.
5. **`sdlc-reset-hard` keeps warning** in a set-up repo: it also reminds the agent about its own uncommitted work,
   which this guard lets through.

## Consequences

- The agent's own clean-up (a scratch folder, a reset of its own edits) isn't questioned. A new session deleting
  what an earlier session or the user left uncommitted is.
- Checked live (Claude Code headless, Sonnet, the plugin loaded in a repo that was never set up): `rm -rf` of a
  folder made in the session ran; `rm -rf` of a folder holding a never-committed file dated before the session did
  not, and the agent reported the guard's reason.
- Not measured: how often it asks. The session history holds commands, not the files' state at the time. The upper
  bound is the commands it reads: 0.24% for `rm -r`, 0.01% each for reset and clean.
- A file the user edits in their editor during the session counts as the session's.
- Not covered: PowerShell's `Remove-Item -Recurse`, `find -delete`, a delete inside a script, a target reached by
  a `cd` in the same command, `git checkout <path>` of one file, a force push on main that names another remote
  branch form.
- In Codex, Cursor and Antigravity an ask denies (ADR 0048); whether they send a transcript with timestamps is
  unchecked, and without one the guard stays silent there.
