# Big work and autopilot

## 19. A big feature becomes a backlog

Use this for M or L work with several distinct parts that won't fit one session. Never for S, and never for a 1–2 file change.

```mermaid
flowchart LR
    D["Define<br/>backlog.md: B1, B2, B3…<br/>you approve all at once"] --> P1["B1: plan-B1.md, build,<br/>verify.py, commit"] --> P2["B2: …"] --> P3["B3: …"] --> FC["Feature close:<br/>one Review over the whole branch"] --> SH["Ship + Learn<br/>stops at PR"]
```

1. **Define** writes `backlog.md` in `.sdlc/state/<feature>/`: one row per part (`B1`, `B2`, …), each testable on its own, with its ACs, dependencies and size. The state file's `## Tasks` outlines each part.
2. **Each part:** writes `plan-B<n>.md`, builds until `verify.py` passes, commits, and updates `## Handoff` so a fresh session can continue. There's **no review per part**, and parts run back to back without asking.
3. **It stops** only for a backlog change that adds scope, or at a hard stop. To review every part yourself, say so: it records `Slice gates: plan, commit` (either or both).
4. **Low context:** it stops at a part boundary with `Build · B<n> <title> · done (<commit>) · next: B<m> <title>. Run /clear, then /sdlc:start.` To run a specific part once its dependencies are done, use `/sdlc:start B<n>`.
5. **Feature close:** all parts land together, in one Review over the whole branch ([6](Everyday-work.md#6-choose-the-reviews-and-act-on-findings)), then Ship.

## 20. Run a backlog on autopilot

Autopilot is opt-in, and it isn't the Ralph loop ([11](#11-run-an-autonomous-loop)). It comes in two forms:

| | In this session | Headless (Claude Code only) |
|---|---|---|
| **Start** | Say `autopilot` (or "run the rest unattended") | `python3 <plugin>/scripts/autopilot.py [--permission-mode <mode>] <feature>` in a terminal at the repo root |
| **Runs** | Every remaining part, then feature close, in this session | Each part in a fresh headless session (`/sdlc:start B<n> --autopilot`), then feature close |
| **Context** | No stop for context: each part's commit and handoff carry it past compaction | A fresh session per part |
| **Review** | Takes the agent's recommendation | Same, recorded |
| **Would ask** (scope change) | Marks that part blocked and continues with the others. A hard stop ends the run | Marks the part `blocked: <reason>` in `backlog.md`, adds an open question, and stops |
| **Permissions** | The session's own | See below |

**Headless permissions.** The sessions must be able to edit files and run git, your commands, and the plugin's scripts (`state.py`, `backlog.py`). The scripts live in the plugin folder, so add it to `permissions.additionalDirectories` if they're denied. Setup's allowlist covers only your commands, so pass `--permission-mode` or widen the allowlist. A denied session leaves its part unchanged (`B<n> is still todo after its run`). Autopilot passes the mode to `claude` as given and **never adds a permission-bypass flag**.

**Headless stops** on: an open trust-anchor notice, an inactive feature, a blocked part, nothing ready, a failed session, a run that left its part unchanged, or a feature close that didn't reach Ship. It prints one JSON object with the reason and the parts it ran. Fix the cause in a normal session (for a blocked part: `/sdlc:start B<n>` and answer its question), then run the same command again.

**When it finishes,** Review and Ship are done. **The merge still waits for you**: say merge in a normal session (`/sdlc:start`).

## 21. The closed loop: intake and observe

Opt-in ([spec 14](../specs/14-closed-loop.md)): a repo that never runs these commands has no queue and works as before.

1. **Intake.** `/sdlc:intake` gathers work sdlc already finds (open GitHub issues, filtered by config `intake.labels` when set; `todo.md`'s `## Open` lines; the newest code-health report's findings you haven't dismissed, a dismissal matching the finding's area, path and title; observe findings) into `<docs>/queue.md`, one row per request with its source, a size and a priority. An issue labelled `priority:high|normal|low` or `size:S|M|L` keeps those values instead of a guessed one, and a `type:<name>` label (`type:bug`) is shown and noted in the row's reason; two labels that disagree, or a value outside these (`size:XL`), are left out and named under the collect's errors. Nothing already queued, or named by an active feature, is added twice.
2. **Approve.** You approve each row yourself: the `Approve item` question (Approve or Leave it), which shows the row's ID and request and nothing else (`Approve Q-002: <request>?`; an Approve to a question that says more counts for nothing), or type `approve Q-<n>`. No label, size or config key approves one. Like plan approval, the record is notice-level ([Limitations](Limitations.md)), unless a control app is registered (config `control_app`): then only your click in the app approves a row, and `intake.py list` gives the app the rows.
3. **Run.** `/sdlc:start Q-<n>` runs one approved row through the four phases, the feature named `…-q<n>-…`. From a terminal, `python3 <plugin>/scripts/autopilot.py --queue [--permission-mode <mode>]` runs approved rows one at a time in fresh headless sessions (`/sdlc:start Q-<n> --autopilot`). It stops when no approved row is left, a feature is still active, the newest shipped item's PR is still open (one feature in flight until you merge or close it), an item blocks (`blocked: <reason>` in the queue, its question in the feature's open questions), a run leaves its row unchanged, or a trust-anchor notice is open. It never adds a permission-bypass flag.
4. **Observe.** After you merge, `/sdlc:observe` (or `/sdlc:observe <feature>`) checks CI on the merge commit and on the default branch (a repo with no CI gets one `no CI` row, not two inconclusive ones), reruns each acceptance test on the default branch in a temporary worktree (a failure is rerun at the merge commit to tell a regression from a later breakage; a test whose tool this machine lacks is inconclusive, not a regression), reads the deploy's `release.md` and the linked issue, and writes `observe.md` with `holds`, `regressed` or `inconclusive`. Each problem becomes a new queue row for you to approve. It never reverts, deploys, reopens, comments or touches your checkout.

## 11. Run an autonomous loop

The **Ralph loop** repeats one task in the current session. It needs the companion plugin (`/plugin install sdlc-extras@sdlc`, then restart). Use it for one well-specified task with a finish a machine can check:

```
/sdlc-extras:ralph-loop "Make all tests in tests/export pass" --completion-promise "DONE" --max-iterations 15
```

- **Always** set `--max-iterations`.
- Cancel with `/sdlc-extras:cancel-ralph`.
- Use it inside Build only; Review still runs afterwards.
