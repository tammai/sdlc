---
type: gotcha
title: Hardening an agent-writable record with a command-text guard doesn't converge
description: Each review round found new routes past a guard on .sdlc/.work records, and fixes added keys that broke more; cut scope instead.
tags: [hooks, review, guards]
updated: 2026-12-13
---

# Hardening an agent-writable record with a command-text guard doesn't converge

## Symptom
In `2026-11-25-m-approval-hardening`, review rounds 2–6 each failed with 4–5 highs. They fell into two groups:
- **New routes past the guard.** A guard on writes to `.sdlc/.work/approvals.json` let through PowerShell or host-mapped globs that match dot folders, a junction, a `subst` drive, a glob through an in-repo link and a dangling symlink.
- **Bugs a fix added.** Per-repo approval keys, added for namesakes in nested repos, broke typed `approve`, dialog matching and 3.16's records.

## Cause
Two causes, one per group:
- **The guard.** It reads command text and paths, an open set of spellings, to protect a file the agent can write anyway. That is the recurring defect "a guard that reads command text is the only line".
- **The scope.** Each fix widened the design (fail-closed rules, keys, a namesake refusal), and the next round reviewed the new code.

## Fix
After a second failed round whose highs come from the last round's fixes, stop fixing and propose cutting scope: since 2026-12-02 the `Review cap` question offers `Cut scope` and recommends it then (`flow-review.md` step 3), and Define names a guard's state or structural check up front.
- Drop the text guard. Keep the record notice-level, as `docs/wiki/Limitations.md` says.
- Put the state that matters where a hand edit or a wipe doesn't reach it by accident. Here that was the tracked state file's `Approval floor:` line, written in the same step as the state change.
- Leave rare cases (nested-repo namesakes) as todos.

Round 7 passed once the change was back to that core.

## Again in 2026-11-29-l-code-health-round-2
Guarded changes had to see a `.gitignore` change that hides a watched folder. Matching the new ignore line by its text failed three review rounds. The misses were a folder hidden whole, a project below the git top level, a leading or escaped space, `.git/info/exclude`, and a reordered line. What converged was deciding by what the folder holds: a watched file written since Base, whatever rule hides it. A new committed line now counts only when found by git's own line number. Prefer facts git or the filesystem state to text you parse.
The last gap, an old file hidden by a reordered line or a deleted `!` negation (round-3 L3), closed the same way: git's own ignore decision with Base's `.gitignore` files laid out in a temporary work tree, not a diff of the lines.


## Again in 3.30.0
Two features hit the same wall: a match on text that another program reads its own way.
- **2026-12-12-m-gh-207-secrets-guard** (the secrets guard) failed security review twice on filters judged with `fnmatch` while `rg`, git and the Grep tool read `**/`, braces and folders their own way. Round 3 passed once one matcher per tool's semantics replaced the ad hoc checks. Where the walk could not finish, failing closed was the owner's call: the deny names the tools that respect `.gitignore`, so a wrong deny costs one rerun.
- **2026-12-12-l-closed-loop** (spec 14) found a queue row's owner by searching the Status cell for the feature's name, so a free-text reason naming it matched too (rounds 1 and 2). It converged when the match followed the status's closed grammar (`started: <f>`, `done: <f>`, `blocked: <reason> (<f>)`).

Both are in `.sdlc/recurring-defects.md`. The lesson holds: decide by a structure (a grammar, the tool's own semantics, a fact the filesystem states), not by spellings you search for.
