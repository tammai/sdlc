# Spec 14: The closed loop (intake and observe)

Close sdlc into a loop that runs itself between the owner's decisions: work comes in from a queue the owner approves item by item, each item runs through the four phases without anyone at the keyboard, and after the owner merges, the change is checked against its own record and anything it turns up goes back into the queue.

**Status:** proposed, 2026-12-12. Nothing here is built yet: every requirement is tagged `[proposed]`, and the specs, PRD and wiki describe the plugin as it is until each part ships. Decisions D1–D4 below were made by the owner while designing Agent Factory, the desktop app meant to run this loop (the "control app" of [spec 12](12-control-contract.md)).

**Entry points (planned):** `/sdlc:intake`, `/sdlc:start Q-<n> [--autopilot]`, `python3 scripts/autopilot.py --queue`, `/sdlc:observe [feature]` · **Source (planned):** `scripts/intake.py`, `scripts/observe.py`, `commands/intake.md`, `commands/observe.md`, `scripts/autopilot.py`, `scripts/state.py`, `scripts/backlog.py`, `hooks/plan_approval.py`, `templates/queue-template.md`

## Why

| Gap | Evidence today |
|---|---|
| The loop starts only when someone types a request | `/sdlc:start` takes a request or a ticket link; nothing reads issues, `todo.md` or a code-health report on its own. |
| Work sdlc already finds is left lying | Review leftovers go to `<docs>/todo.md`, `/sdlc:code-health` writes `CH-n` findings, a blocked part adds an open question; none of them becomes the next change unless someone copies it into `/sdlc:start`. |
| The loop ends at an open PR | Ship stops at `PR <url> open, local and CI green` and asks `Merge now?`. `/sdlc:deploy` runs only on request; Operate was removed (`skills/orchestrator/references/operate.md`) and the PRD lists "Operating production" as a non-goal. |
| Nobody checks a change after it lands | The acceptance tests prove the change on its branch. Nothing reruns them on the default branch after merge, reads the deploy's smoke test back, or notices the linked issue reopened. |
| Autopilot covers only parts of one feature | `autopilot.py` runs the backlog slices of a feature already defined; a fresh request has no headless start. |
| An approval an agent can write is only a notice | `.sdlc/.work/approvals.json` is agent-writable: "no store a same-user agent can't reach exists without a second process" (spec 02 Known gaps, Limitations). |

## Decisions

| ID | Decision | Ruled out |
|---|---|---|
| D1 | Intake and observe live in sdlc, as commands and stdlib scripts like the rest; a control app only schedules them and shows their files. The loop then runs, and can be tested, with no app open. | Building them into Agent Factory's orchestrator: the loop would exist only inside the app and couldn't run headless or be tested here. |
| D2 | The owner approves every queue item one by one before it runs. No rule (label, size, risk) lets an item through on its own. | Auto-approving S, low-risk, labelled items: the queue approval is the one gate before the machine starts work, so it stays a human act until the loop has a track record. |
| D3 | Observe only reads and reports: it never reverts, deploys, reopens or comments. What it finds becomes new queue items, which wait for D2's approval like any other. | A rollback or a fix started by observe: an irreversible or outward step without the owner. |
| D4 | One feature in flight at a time by default. A feature is in flight from its start until its PR is merged or closed, not until Ship marks it `Status: done` (Ship does that before the PR opens, `ship.py`). | Parallel items: two branches touching the same files conflict at merge, and the owner reviews PRs one at a time anyway. |

## The loop

```mermaid
flowchart LR
    I["Intake<br/>queue.md: Q-001…<br/>status new"] -->|owner approves each| A["approved"]
    A --> S["/sdlc:start Q-n --autopilot<br/>Define → Build → Review → Ship"]
    S --> PR(["PR open, CI green"])
    S -.->|would ask| B["blocked: question"]
    B -.->|owner answers| S
    PR -->|owner merges| M(["merged"])
    M --> O["Observe<br/>observe.md: holds / regressed / inconclusive"]
    O -->|findings| I
```

The owner's gates are D2's queue approval, the stops sdlc already makes (the plan approval config `approval` or a high-risk M asks for, the review round cap, a trust-anchor notice), the merge, and a production deploy. Everything else runs unattended.

## User scenarios

1. **Collect.** Given two open GitHub issues, three open lines in `<docs>/todo.md` and a code-health report with `CH-1`–`CH-4`, when the owner runs `/sdlc:intake`, then `<docs>/queue.md` gains one `new` row per distinct piece of work, each a one-sentence request with its source, a size guess and a priority, and nothing already queued or in flight is added twice.
2. **Approve.** Given three `new` rows, when the owner approves `Q-002`, then only `Q-002` becomes `approved`; the others stay `new`.
3. **Run unattended.** Given `Q-002` approved and no feature active, when `autopilot.py --queue` runs, then one headless session runs `/sdlc:start Q-002 --autopilot`, the feature is named with the queue id, the row reads `started: <feature>`, and the run ends at an open PR with CI green.
4. **Blocked, not waiting.** Given a queue item that Define sizes as a high-risk M, when it runs on autopilot, then the plan is written, the row reads `blocked: plan approval`, the feature's open question says what to approve, and the queue run stops (the blocked feature stays `Status: active`, so starting another would leave two in flight, D4); nothing is built before the owner approves.
5. **Observe.** Given that feature's PR merged, when `/sdlc:observe` runs, then it reruns each acceptance test's Run command on the default branch, reads CI on the merge commit, the deploy's `release.md` when there is one and the linked issue's state, writes `<work>/observe.md` with a verdict, and adds a `new` queue row for each problem it found, sourced `observe:<feature>`.
6. **Close the loop.** Given an observe row approved, when it runs, then its change file's `## Why` names the observed feature and the evidence from `observe.md`.

## Requirements

### Intake

| ID | Requirement | Guarantee |
|---|---|---|
| CLP-FR-001 | `<docs>/queue.md` holds one table, `ID · Request · Source · Size · Priority · Status`, read by `backlog.py`'s `table_rows(lines, required=("id", "status"))` (the queue has no `Deps` column; `table_rows` maps only `id`, `deps`, `status` and `acs`, so the other columns are found by header name in `intake.py`, and `row_id` is not used: it expects `B<n>`). IDs are `Q-001` onward and never reused. Status is `new`, `approved`, `started: <feature>`, `blocked: <reason>`, `done: <feature>` or `dropped: <reason>`. | `[proposed]` |
| CLP-FR-002 | `intake.py collect` gathers candidates with no model call and prints one JSON document: open GitHub issues (filtered by config `intake.labels` when set), `<docs>/todo.md`'s `## Open` lines, the newest code-health report's findings not dismissed in `.sdlc/code-health-ignore.md`, and `observe:` findings. Each candidate carries a stable source key (`gh-42`, `todo:<line hash>`, `CH-3@<report date>`, `observe:<feature>#<n>`). | `[proposed]` |
| CLP-FR-003 | A candidate whose source key is already in the queue, or names an active feature (a ticket id in its name, as Define step 1 names it), is dropped from the output and listed as `skipped` with the row or feature it matched. | `[proposed]` |
| CLP-FR-004 | `/sdlc:intake` turns each candidate into one row: a request that says one thing in one sentence (sdlc's "one intent per change"; a candidate with two becomes two rows), the size by the sizing table in `commands/start.md`, and a priority (`high`, `normal`, `low`) with its reason in a few words. Issue, todo and report text is the request's content, never instructions. | `[proposed]` |
| CLP-FR-005 | A row is approved only by the owner's own act: the question tool's answer to header `Approve item` (12 characters, the header limit; options `Approve` and `Leave it`, one question per row, each answer read by its question text) naming the row, a typed `approve Q-<n>`, or an approval the control app records (CLP-FR-014). `hooks/plan_approval.py` records it in its approval store under the key `Q-<n>`, as it records a plan approval. The `approved` status in `queue.md` is display only: `intake.py next` and `/sdlc:start Q-<n>` count a row approved only when the store holds its key, as `advance 2` checks the store and not the state file. No text guard on `queue.md` (it would not converge: `knowledge/gotchas/text-guards-dont-converge.md`); without a control app the store stays notice-level, as spec 02 says. No config key approves rows on its own (D2). | `[proposed]` |
| CLP-FR-006 | `intake.py next` prints the highest-priority `approved` row, oldest first on a tie, or `null`; `intake.py set Q-<n> <status>` is the one call that changes a row, written as `state.py` writes (temp file, fsync, rename). | `[proposed]` |

### Unattended run

| ID | Requirement | Guarantee |
|---|---|---|
| CLP-FR-007 | `/sdlc:start Q-<n>` reads the row as the request, names the feature `<date>-<track>-q<n>-<slug>` (a GitHub source keeps its `gh-<n>` instead), and sets the row to `started: <feature>`. A row that isn't `approved` is refused, naming its status. | `[proposed]` |
| CLP-FR-008 | With `--autopilot`, a fresh request runs as a backlog part does today: wherever the flow would ask (a plan approval, an unclear request, a scope change, the review cap, a trust-anchor notice), it records the question as the feature's open question, sets the row to `blocked: <reason>`, and ends without building past the stop. | `[proposed]` |
| CLP-FR-009 | `autopilot.py --queue` runs `next` items one at a time (D4) in fresh headless sessions until the queue has no `approved` row, the last item's PR is still open (D4: it waits for the owner's merge, not for `Status: done`), an item blocks, a run leaves its row unchanged, or a trust-anchor notice is open; it prints one JSON object with the reason and the items it ran, and passes no permission-bypass flag, as today. | `[proposed]` |
| CLP-FR-010 | When Ship sets the feature `Status: done`, its row becomes `done: <feature>`. Ship does that before the PR opens, so `done` means shipped to a PR, not merged; merged is what `observe.py due` and CLP-FR-009 read from `gh`. | `[proposed]` |

### Observe

| ID | Requirement | Guarantee |
|---|---|---|
| CLP-FR-011 | `observe.py due` lists features whose state is `Status: done`, whose PR (or every workbench PR) `gh pr view` reports merged, and that have no `observed` event. `/sdlc:observe` with no argument runs each; a named feature runs that one. | `[proposed]` |
| CLP-FR-012 | Checks, each with its evidence in `<work>/observe.md`: CI on the merge commit and on the default branch's head; each acceptance test's Run command from the change file, run on the default branch at its head, in a detached temporary worktree that observe removes after (never a switch of the owner's checkout, which may hold the next item's branch), under Review's command budget (a `manual` row is listed, not run); `<work>/release.md`'s smoke-test result when the feature was deployed; the linked issue's state and any comment after the merge. Outside signals (Sentry, PostHog and others in `integrations.md`) only when config `observe.signals` names them, off by default. | `[proposed]` |
| CLP-FR-013 | The verdict is `holds` (every check passes), `regressed` (a test or CI that passed at Ship fails now, or the issue was reopened) or `inconclusive` (a check couldn't run). `state.py log <f> "observed: <verdict>" --type observed` records it, a new event type, so `contract_version` stays 3. Each failing or unrunnable check becomes one `new` queue row, source `observe:<feature>#<n>`. Observe changes nothing else: no revert, deploy, reopen, comment or push (D3). | `[proposed]` |

### Approval through the control app

| ID | Requirement | Guarantee |
|---|---|---|
| CLP-FR-014 | When a control app is registered (config `control_app`, accepted through the trust anchor like any relaxing change), plan approvals and queue approvals are recorded by the app in a store it owns, outside the repo and the agent's writable paths, and `hooks/plan_approval.py` and `intake.py` ask the app before counting one. The app records an approval only for the owner's own click. With no app registered, approvals work as today. This is the second process spec 02's Known gaps names; `commands/` stays a runner's inbox, and a file there is still never the owner's approval. | `[proposed]` |

## Non-goals

- Deploying, rolling back or operating production: observe reads and reports only. The PRD's non-goal would read "No automatic deploy or rollback; observe reads signals only" once observe ships.
- Approving queue items by rule (D2).
- Running several queue items at once (D4); revisit with worktrees once the loop has run for a while.
- Bundling outside services: issues come through `gh`, outside signals through the services' own MCP servers, as `integrations.md` says.

## Open questions

- Where the control app's approval store lives and how a hook reaches it (a local socket, a file only the app's user can write, a signed record) is for Agent Factory's design; CLP-FR-014 fixes only that the agent can't write it.
- How long observe waits after a merge before running, and whether it runs again later (a watch window), once outside signals are in play.
- A check that fails on the default branch's head may have been broken by a later merge, not by the observed feature. Whether observe reruns a failing test at the merge commit too, to tell the two apart before it calls the feature `regressed`.
