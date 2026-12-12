# The closed loop: intake queue, unattended start per queue item, observe after merge

## Why

**Request (verbatim):** Implement docs/specs/14-closed-loop.md (the closed loop: intake queue, unattended start per queue item, observe after merge)

The spec is [docs/specs/14-closed-loop.md](../../docs/specs/14-closed-loop.md) (revision 5e704a8): its Why, decisions D1–D4, scenarios 1–6 and requirements CLP-FR-001..014 are the source; this file is their index plus the tests.

**The user's words:** the owner approved the plan (relayed by the coordinator), kept CLP-FR-014 a todo, chose the merge-commit rerun for open question 3, and added a hard constraint, in Must never break: no behaviour change without the queue or a control app. The coordinator's brief: split into parts in the suggested order (intake; queue approvals; `/sdlc:start Q-<n>` and `--autopilot` for a fresh request; `autopilot.py --queue`; observe and the `observed` event; CLP-FR-014 last, or a todo if it needs Agent Factory's open design). Each part that ships flips its requirements' tag from `[proposed]`, and the spec's Status, the specs README row, the PRD non-goal and the wiki follow the stale-docs audit. Every owner decision goes to the coordinator; no approval is recorded by the agent; the PR is never merged.

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| The queue is `<docs>/queue.md` (here `.sdlc/queue.md`), one table read through `backlog.table_rows(lines, required=("id", "status"))`; `intake.py` finds Request, Source, Size and Priority by header name | A JSON queue | The spec (CLP-FR-001) and the owner reads it in a PR like `backlog.md` |
| `intake.py` holds every queue write: `add` (new rows from `/sdlc:intake` or observe, next free id after the highest ever written, dropped rows included), `set`, `next`, `start`, `done`, `collect`; each write is temp file, fsync, rename (`state.write_atomic`) | Writing `queue.md` with the file tool | CLP-FR-006: one call changes a row; the recurring defect "no fsync before rename" |
| Queue approvals live in `hooks/plan_approval.py`'s store under `Q-<n>`, written by that hook from the `Approve item` dialog answer (each question's own answer, read by its question text) or a typed `approve Q-<n>` | A text guard on `queue.md`; an `approved` status that counts | CLP-FR-005 and `knowledge/gotchas/text-guards-dont-converge.md`: the state check is the store, read by `next`, `set … approved` and `start`; the store stays notice-level (spec 02, Limitations) |
| `intake.py set Q-<n> approved` is refused unless the store holds `Q-<n>`, so the display status can't run ahead of the owner's act through the one writer | Letting `set` write any status | A structural check behind the display, no command-text parsing |
| `intake.py start Q-<n> <feature>` spends the approval (drops `Q-<n>` from the store) as it writes `started: <feature>`, as leaving Define spends a plan approval | Keeping the key | A row set back to `approved` by hand can't run again without the owner |
| A row finds its feature by name: `-q<n>-` in the feature name, or for a GitHub source `-gh-<n>-` with that row's Source `gh-<n>` (CLP-FR-007's naming) | A new state-file field | `FIELDS` and the contract stay as they are; the name is already fixed by Define step 1 |
| Ship marks the row `done: <feature>` right after its `state.py set … Status done` (ship.py calls `intake.done`); no queue or no matching row is a no-op, never a refusal | Marking it in the orchestrator text only | CLP-FR-010 tested in code; a repo with no queue ships as today |
| `autopilot.py --queue` treats a feature as in flight while any state file is `Status: active`, or a `done: <feature>` row's PR (`gh pr list --head <feature> --state all`) is still open | Reading only `Status:` | D4 as revised: in flight until the PR is merged or closed |
| `observe.py run` checks out the default branch's head with `git worktree add --detach <tmp>` and removes it in a `finally`; the owner's checkout is never switched; each Run command runs there under config `review_budget` (`sdlc_scopes.review_budget`) | `git switch` in the owner's checkout | CLP-FR-012: the owner's checkout may hold the next item's branch |
| `observed` is a new event type on `state.py log --type`; `CONTRACT_VERSION` stays 3 | A new subcommand | Spec 12: adding an event type keeps the version |
| A Run command that fails on the default branch's head is rerun at the feature's merge commit in the same detached worktree: fails there too → `regressed`; passes there → `inconclusive`, with a queue row saying head breaks it but the merge commit passes (a later merge broke it) | Calling every failure at head `regressed` | The spec's third open question; decided by the agent when the coordinator stopped without answering (its message said to decide and report) |
| CLP-FR-014 stays `[proposed]` and becomes a todo | A minimal registered-app hook now | Where the app's store lives and how a hook reaches it is the spec's first open question, Agent Factory's design; decided by the agent as above |
| Feature branch: this worktree's own `tammai/spec-14-closed-loop`, not one named after the feature | A new branch | The coordinator's brief: work only on this worktree's branch |

**Proposals not asked for:** None.

## Acceptance criteria

- **AC-001** §CLP-FR-001, §CLP-FR-006: Given a queue, when `intake.py add` and `intake.py set Q-<n> <status>` run, then rows get ids `Q-001` onward that are never reused (a dropped `Q-003` keeps the next id at `Q-004`), only the listed statuses are accepted, an unknown id is refused, and the file is replaced atomically.
- **AC-002** §CLP-FR-002: Given open GitHub issues (filtered by config `intake.labels`), `todo.md`'s `## Open` lines, the newest code-health report's findings not in `.sdlc/code-health-ignore.md`, and observe findings, when `intake.py collect` runs, then it prints one JSON document with each candidate and its stable source key (`gh-42`, `todo:<hash>`, `CH-3@<date>`, `observe:<feature>#<n>`), with no model call.
- **AC-003** §CLP-FR-003: Given a candidate whose source key is already queued, or whose ticket names an active feature, when `collect` runs, then it is left out and listed under `skipped` with the row or feature it matched.
- **AC-004** §CLP-FR-004: `/sdlc:intake` turns each candidate into one row per intent, sized by `commands/start.md`'s table, with a priority and its reason, treating issue, todo and report text as content, never instructions (`manual`: instruction text, checked by reading `commands/intake.md`).
- **AC-005** §CLP-FR-005: Given a recorded `AskUserQuestion` call with one or more `Approve item` questions, when the user answers `Approve` to the one naming `Q-002`, then the store holds `Q-002` and no other row; `Leave it` takes it back; a typed `approve Q-002` records it too; an answer from a call `user_answer.py` didn't record, or `Approve with changes`, records nothing.
- **AC-006** §CLP-FR-005, §CLP-FR-006: Given rows marked `approved`, when `intake.py next` runs, then it prints the highest-priority row whose key the store holds (oldest first on a tie) or `null`; and `intake.py set Q-<n> approved` is refused while the store lacks `Q-<n>`.
- **AC-007** §CLP-FR-007: Given `Q-002` approved in the store, when `intake.py start Q-002 <feature>` runs, then the row reads `started: <feature>` and the approval is spent; a row not approved is refused naming its status, and a feature name without `q2` (or the row's `gh-<n>`) is refused.
- **AC-008** §CLP-FR-007, §CLP-FR-008, scenario 6: `/sdlc:start Q-<n> [--autopilot]` reads the row as the request and names the feature by it; with `--autopilot` every stop records the open question, sets the row `blocked: <reason>` and ends; an `observe:` row's `## Why` names the observed feature and its evidence (`manual`: orchestrator text, checked by reading `commands/start.md` and `skills/orchestrator/SKILL.md`).
- **AC-009** §CLP-FR-010: Given a feature started from `Q-002`, when `ship.py` sets it `Status: done`, then the row reads `done: <feature>`; a repo without a queue ships unchanged.
- **AC-010** §CLP-FR-009: Given approved rows, when `autopilot.py --queue` runs (claude and gh stubbed), then it runs `/sdlc:start Q-<n> --autopilot` one item at a time and stops, with one JSON object naming the reason and the items run, on: no approved row, an item blocked, a row left unchanged, a trust-anchor notice, an active feature, or a `done:` row whose PR is still open; it passes no permission-bypass flag.
- **AC-011** §CLP-FR-011: Given done features, when `observe.py due` runs (gh stubbed), then it lists those whose PR is merged and that have no `observed` event, and leaves out an open PR and an observed feature.
- **AC-012** §CLP-FR-012, §CLP-FR-013: Given a merged feature, when `observe.py run <feature>` runs, then each acceptance test's Run command runs on the default branch's head in a detached temporary worktree that is removed after (a `manual` row listed, not run), CI, `release.md` and the issue are read, `<work>/observe.md` holds each check's evidence and the verdict (`holds`, `regressed`, `inconclusive`), each failing or unrunnable check is one `new` queue row sourced `observe:<feature>#<n>`, the owner's branch and working tree are unchanged, and nothing is pushed, reverted or commented.
- **AC-013** §CLP-FR-013: `state.py log <f> "observed: holds" --type observed` appends an `observed` event and the snapshot keeps `contract_version` 3.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_closed_loop_intake.py › IntakeQueueTest.test_ids_are_never_reused_and_writes_are_atomic | `python3 -m unittest discover -s tests -t tests -p test_closed_loop_intake.py -k test_ids_are_never_reused_and_writes_are_atomic` |
| AC-002 | tests/test_closed_loop_intake.py › CollectTest.test_collect_gathers_every_source_with_stable_keys | `python3 -m unittest discover -s tests -t tests -p test_closed_loop_intake.py -k test_collect_gathers_every_source_with_stable_keys` |
| AC-003 | tests/test_closed_loop_intake.py › CollectTest.test_queued_or_in_flight_candidates_are_skipped | `python3 -m unittest discover -s tests -t tests -p test_closed_loop_intake.py -k test_queued_or_in_flight_candidates_are_skipped` |
| AC-004 | manual | instruction text in `commands/intake.md`: one intent per row, the sizing table, priority with reason, untrusted content; read in Review |
| AC-005 | tests/test_closed_loop_approval.py › QueueApprovalTest.test_only_the_owners_answer_approves_a_queue_item | `python3 -m unittest discover -s tests -t tests -p test_closed_loop_approval.py -k test_only_the_owners_answer_approves_a_queue_item` |
| AC-006 | tests/test_closed_loop_approval.py › QueueApprovalTest.test_next_and_set_approved_read_the_store | `python3 -m unittest discover -s tests -t tests -p test_closed_loop_approval.py -k test_next_and_set_approved_read_the_store` |
| AC-007 | tests/test_closed_loop_start.py › QueueStartTest.test_start_needs_an_approved_row_and_spends_it | `python3 -m unittest discover -s tests -t tests -p test_closed_loop_start.py -k test_start_needs_an_approved_row_and_spends_it` |
| AC-008 | manual | orchestrator text in `commands/start.md` and `skills/orchestrator/SKILL.md` (kept equal by the existing sync test); read in Review |
| AC-009 | tests/test_closed_loop_start.py › QueueStartTest.test_ship_marks_the_row_done | `python3 -m unittest discover -s tests -t tests -p test_closed_loop_start.py -k test_ship_marks_the_row_done` |
| AC-010 | tests/test_closed_loop_autopilot.py › QueueAutopilotTest.test_runs_items_one_at_a_time_and_stops_for_each_reason | `python3 -m unittest discover -s tests -t tests -p test_closed_loop_autopilot.py -k test_runs_items_one_at_a_time_and_stops_for_each_reason` |
| AC-011 | tests/test_closed_loop_observe.py › ObserveTest.test_due_lists_merged_unobserved_features | `python3 -m unittest discover -s tests -t tests -p test_closed_loop_observe.py -k test_due_lists_merged_unobserved_features` |
| AC-012 | tests/test_closed_loop_observe.py › ObserveTest.test_run_checks_in_a_detached_worktree_and_queues_findings | `python3 -m unittest discover -s tests -t tests -p test_closed_loop_observe.py -k test_run_checks_in_a_detached_worktree_and_queues_findings` |
| AC-013 | tests/test_closed_loop_observe.py › ObserveTest.test_observed_is_an_event_type_and_keeps_contract_3 | `python3 -m unittest discover -s tests -t tests -p test_closed_loop_observe.py -k test_observed_is_an_event_type_and_keeps_contract_3` |

## Must never break

- No queue item runs without the owner's own act: no config key, label, size or file write by `intake.py` approves one (D2). The store is notice-level against a same-user agent, as spec 02 says: a crafted write to `.sdlc/.work/approvals.json` gets past it.
- A plan approval works exactly as before: the `Approve plan` header, typed `approve <feature>`, spending on leaving Define, and other prompts taking back waiting features' approvals.
- Observe never switches, commits, pushes, reverts, deploys, reopens or comments (D3); the owner's checkout and branch are as they were after it, also when a check fails or times out.
- `autopilot.py <feature>` (the backlog mode) behaves as today; `--queue` passes no permission-bypass flag.
- Only `Q-<n>` (validated) and `B<n>` ever reach a headless session's command line; issue, todo and report text never does.
- Every script prints one JSON object and never a traceback; contract_version stays 3.
- **The owner's constraint (2026-12-12, relayed by the coordinator): with no queue and no control app the plugin behaves exactly as before.** Everything is additive and opt-in: it acts only when the user runs `/sdlc:intake`, `/sdlc:observe`, `/sdlc:start Q-<n>` or `autopilot.py --queue`. No new required config key; no setup or upgrade step writes `queue.md`; a missing `queue.md` is never an error or a warning in doctor or status. A request that isn't `Q-<n>` parses as now (empty, `B<n>`, `--autopilot` alone, a ticket link). `autopilot.py FEATURE` keeps its interface, flags, stop reasons and JSON. `ship.py` on a feature with no queue row adds no output, refusal or file write. The hooks add no denial, prompt or latency for anyone not using the queue; existing plan-approval records and keys, a typed `approve <feature>` and the `Approve plan` header work as now, and a `Q-<n>` key (upper case; feature names are lower case) never collides with or shadows a feature's key. Existing tests pass with their expectations unchanged. Proved by `tests/test_closed_loop_regression.py` (plain request text, `autopilot.py FEATURE`, `ship.py` with no queue row, plan approval with and without queue keys), regression tests rather than ACs since they pass on main by design.

## Failure modes

- Untrusted input (issue titles, todo lines, report text) reaching a prompt or a shell → AC-002 (collected as data, no shell), AC-010 (only `Q-<n>` on the command line), AC-004.
- A crash mid-write of `queue.md` → AC-001 (atomic replace).
- Concurrent use: two queue items in flight → AC-010 (D4 stops).
- A check that times out or a worktree that can't be made → AC-012 (`inconclusive`, worktree removed in `finally`).
- Duplicates in stored data → AC-001 (ids never reused), AC-003 (a source key queued once).

## Out of scope

- CLP-FR-014 (control-app approval store): a todo, since it depends on the spec's first open question, Agent Factory's design.
- A watch window or a wait after merge (the spec's second open question): observe runs when invoked; outside signals stay off unless config `observe.signals` names them, and none is read here beyond listing the names.
- Deploying, rolling back, reopening or commenting (D3); auto-approving items (D2); parallel items (D4).

## Review

**What fired:** Code (Track L, Risk high, a Public Surface, a large diff) and Security (Risk high: an approval gate, and untrusted issue text feeding unattended runs). UI didn't fire (no `areas.ui`). Self-chosen (L), as autopilot would. Each ran as a fresh `sdlc:code-reviewer` on the top tier; no dependency audit, since the plugin is stdlib only and nothing was added.

**Round 1 (head 497825b):** both FAIL.
- Code: H1 (a feature's PR found only by a branch named after it), H2 (an open issue counted as regressed), H3 (Ship marking a row by number or source), M1–M5, L1–L7. Fixed: all of these but M6 and L5–L6.
- Security: SEC-01 (high: issue/todo text told onto a double-quoted command line), SEC-08 and SEC-09 (bugs), SEC-02 to SEC-07 and SEC-10–11 (hardening). Fixed: all of them.
- The fixes are in 94a9625. `intake.py add --rows` and `block --reason-file` read text from files. An approval now carries a digest of the row's Request and Source, IDs must be canonical with no duplicates, and keys are nested per repo. There is a queue lock, and a single PR reader (`observe.feature_prs`). Observe refuses a head that lacks the merge commit, regresses an issue only on a `reopened` event, makes evidence one line and keeps only signal ids. The worktree goes in a private folder, with no prune. Commands are read from the change file at the merge commit. `--queue` stops on any error, and `SDLC_AUTOPILOT` stops queue sessions from recording a queue approval. The 11 tests in tests/test_closed_loop_review_fixes.py all fail at 497825b.

**Round 2 (94a9625):** Security PASS, with SEC2-01..04 at medium or low. Code FAIL on R2-H1: `row_of` still found the feature's name anywhere in the status, inside a reason too. That is H3's class, not a new one.
- Review cap reached (`review_rounds` 2). Asked the coordinator. The owner chose **One more fix round** (question tool, header `Review cap`, relayed as msg_c15a66e4d72b).
- The fixes are in e0d5bf3:
  - `owns()` reads the status's closed grammar.
  - `done` is silent for a feature with no row, and `set` refuses `blocked:`.
  - The lock carries a token and takes over a stale lock by rename.
  - An `Approve` counts only for the request the question showed.
  - Headless queue sessions record no dialog plan approval.
  - Recorded PRs are read in their own repo folder, and this repo's open branch PR is always counted.
  - The workbench's own merge commit is required, and events are read with `per_page=100`.
- The 7 tests in tests/test_closed_loop_review_round3.py all fail at 94a9625.

**Round 3 (e0d5bf3):** Code PASS (only a high fails from round 2 on). It confirmed every round-2 finding, code and security, gone in every instance, and the owner's constraint holding.
- Fixed now, test first, closed by `$V` (83a04b8): R3-M1, a repo with no remote stopping the queue on a gh call; R3-L2, `done`'s docstring on an unreadable queue; the stale wording.

**High findings and what fixed them:** H1, H2, H3, SEC-01 and R2-H1, as above, each with tests that fail before the fix.

**Tickets (not bugs in this change, or hardening):**
- M6: a repo with no CI gets two inconclusive rows per observe. List "no CI" instead.
- L5: one gh call per unobserved `done:` row on every loop.
- L6: code-health dismissals matched by area and path, not title.
- R3-M2: `shows()` checks that the question contains the request, not that it is all the question says.
- R3-L1: this repo's PR recorded under a repo name skips the fetch-first refusal.
- R3-L3: a three-writer stale-lock race.
- R3-L4: a workbench PR recorded as a bare number may be listed twice in the evidence.
- R3-L5: no test reads a recorded PR from a cloned app repo's folder, or pins `per_page`.
- SEC2-03 residual: a forged `## PRs` line could still claim a merge when no branch PR exists.

**Manual ACs:** AC-004 (commands/intake.md) and AC-008 (commands/start.md and skills/orchestrator/SKILL.md, the same text). The code reviewer checked both against the spec by reading in rounds 1–3: one intent per row, sizing by start.md's table, priority with a reason, untrusted text as content, rows from a file, feature naming, `intake.py start` before `state.py new`, and an `--autopilot` stop through `blocker raise` plus `intake.py block`.

**Drift:** every changed file is named in a task or a `## Deviations` line of the state file. Locked-test changes: tests/test_closed_loop_autopilot.py (a digest seeded; `red --at 586d56a AC-010`) and tests/test_closed_loop_review_fixes.py (helper use), each with its `test-change` line.

**Owner's constraint:** holds. tests/test_closed_loop_regression.py, test_autopilot.py, test_ship*.py and the approval tests are unchanged and pass. `SDLC_AUTOPILOT` is set only by `autopilot.py --queue`. The full suite passes on Python 3.10: 1226 tests (4 skipped).

**Lessons filed:** three lines in .sdlc/recurring-defects.md (a row's owner read by name search; untrusted text told onto a command line; a feature's PR found by branch name alone).
