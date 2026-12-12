# 2026-12-12-l-closed-loop
Status: done
Process: 3
Change: .sdlc/2026-12-12-l-closed-loop/change.md   (this feature's record for people)
Track: L   (sized up because: several distinct parts (spec 14: intake, approvals, unattended start, queue autopilot, observe); footprint: 24 files)
Risk: high   (an approval gate (queue approvals in plan_approval's store) and untrusted issue text feeding unattended runs)
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-12-12
Base: 586d56a
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: 83a04b8 tree 193f9fc8eff6a04714811049c1981192ffdf5762
Slice: B6   Slice base: bde10ec   Slice gates: none
Current: Stage 4 – Ship

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [x] 2 Build
- [x] 3 Review   — the change file's ## Review
- [ ] 4 Ship     — PR: (Learn: knowledge, recurring-defects.md)

## How the build runs
parts in this session, one commit each (backlog.md); the session carries on after compaction from the record

## Handoff
- queue rows read by backlog.table_rows(lines, required=("id","status")): scripts/backlog.py:188
- approval store: hooks/plan_approval.py load/record/forget at .sdlc/.work/approvals.json under sdlc_scopes.gate_root; state.approval_store
- dialog answers: user_answer.answered reads only the first question per header; read each question's answer by its text (knowledge/gotchas/question-tool-answer-is-not-a-prompt.md)
- ship.py:385 sets Status done; autopilot.py backlog mode must stay as is (tests/test_autopilot.py)
- gh-207 worker edits hooks/pretooluse.py and hooks/hooks.json: avoid both

## Tasks
1. **B1 Intake queue** — AC-001 AC-002 AC-003 AC-004
   - Files: `scripts/intake.py`, `templates/queue-template.md`, `commands/intake.md`, `tests/test_closed_loop_intake.py`
2. **B2 Queue approvals** — AC-005 AC-006
   - Files: `hooks/plan_approval.py`, `scripts/intake.py`, `tests/test_closed_loop_approval.py`
3. **B3 Start a queue item** — AC-007 AC-008 AC-009
   - Files: `scripts/intake.py`, `scripts/ship.py`, `commands/start.md`, `skills/orchestrator/SKILL.md`, `skills/orchestrator/references/backlog-slices.md`, `skills/orchestrator/references/flow-define.md`, `tests/test_closed_loop_start.py`
4. **B4 Queue autopilot** — AC-010
   - Files: `scripts/autopilot.py`, `tests/test_closed_loop_autopilot.py`
5. **B5 Observe** — AC-011 AC-012 AC-013
   - Files: `scripts/observe.py`, `commands/observe.md`, `scripts/state.py`, `tests/test_closed_loop_observe.py`
6. **B6 Close-out docs**
   - Files: `docs/specs/14-closed-loop.md`, `docs/specs/README.md`, `docs/specs/12-control-contract.md`, `docs/specs/09-autonomous-loop.md`, `docs/prd.md`, `README.md`, `CHANGELOG.md`, `docs/wiki/Commands.md`, `docs/wiki/Big-work-and-autopilot.md`, `docs/wiki/Limitations.md`, `docs/wiki/Configuration.md`, `.sdlc/todo.md`

## Public Surface
- command `/sdlc:intake` — AC-004
- command `/sdlc:observe` — AC-011
- command `intake.py` — AC-001
- command `observe.py` — AC-011
- command `autopilot.py --queue` — AC-010
- config `intake.labels` — AC-002
- config `observe.signals` — AC-012

## Test lock
- `tests/test_closed_loop_approval.py` sha256:c53b5affa92c7feae4f25e70b5d109ef29681e3c8c12b48c1771ab670094d774
- `tests/test_closed_loop_autopilot.py` sha256:60d4edd6b0fe30c55c3627f012965b66d8793a8c69536449ff27f9c755bd03c3
- `tests/test_closed_loop_intake.py` sha256:53d3ea037bf81b9620d6a8b3d0e465475ea096c592da2200c2a507d65c930f25
- `tests/test_closed_loop_observe.py` sha256:d1084883900eea0125c96c5bb0ec02bb4ddb8fe8b91adb45a864220d87a9d4bc
- `tests/test_closed_loop_start.py` sha256:28f331eafc81aef32895c1f179df5cc3fea232d11aa1ce09788d0a724f4520ed

## Gate log
- 2026-12-12 Stage 1: pass — plan approved by the owner (Approve plan, relayed by the Orca coordinator, msg_9a477ad42560); FR-014 a todo; open question 3: rerun at the merge commit
- 2026-12-12 Stage 2: pass
- 2026-12-12 review: ran code and security (Track: L, Risk: high, a Public Surface), self-chosen: L
- 2026-12-12 Stage 3: fail — review r1: code H1-H3, M1-M2, L1-L3; security SEC-01, SEC-08, SEC-09; fixing those and the medium bugs
- 2026-12-12 Stage 2: pass
- 2026-12-12 review cap: asked the coordinator (msg_3e2ef5249dd4); it stopped without answering and told the worker to decide (msg_91c7f5fa1853); chose one more fix round (no waiver, no cut)
- 2026-12-12 Stage 3: fail — review r2: code R2-H1 (row_of by status shape), plus R2-M1, R2-M2, R2-L1..L4, SEC2-01..04
- 2026-12-12 review cap: the owner chose One more fix round (question tool, header Review cap, relayed by the coordinator, msg_c15a66e4d72b)
- 2026-12-12 Stage 2: pass
- 2026-12-12 Stage 2: pass
- 2026-12-12 Stage 3: pass

## Deviations
- 2026-12-12 What: run with setup none (no .sdlc/config.json) and the legacy layout. Why: this plugin repo has always run its own features so; the brief names this worktree's branch. Effect: default config (approval high-risk, no skips).
- 2026-12-12 hosts/skills/intake/SKILL.md What: the Codex/Antigravity copy of /sdlc:intake, built by hosts.py build. Why: tests/test_code_health.py checks host copies are current. Effect: one generated file per new command (B5 adds observe's).
- 2026-12-12 task 6 What: B6's docs close-out, which has no ACs, isn't started while earlier parts run. Why: verify skips only tasks whose ACs are all in later parts. Effect: none; B6 touches its files last.
- 2026-12-12 scripts/intake.py module names (Parser, Refused, cell, collect, find, issues, main, number, observed, queue_rel, read_queue, rows, section, set_status, through_link, todos, with_status, write_queue, add, health, config) What: the new script's own functions, read by its siblings (autopilot.py, observe.py, ship.py, plan_approval.py) as state.py's are. Why: verify counts every top-level name of a new script as an export. Effect: the user-facing surface is the intake.py command already in Public Surface.
- 2026-12-12 hooks/user_answer.py What: records an AskUserQuestion call holding an Approve item question even with no feature active. Why: a queue item is usually approved between features, and plan_approval.py trusts only recorded calls. Effect: calls without that header are handled exactly as before.
- 2026-12-12 tests/test_closed_loop_regression.py What: regression tests for the owner's no-queue constraint (plan approval typed and dialog, a Q key never shadowing a feature's). Why: the owner asked for explicit regression tests; they pass on main by design, so they aren't ACs. Effect: B3 and B4 add autopilot, ship and start cases.
- 2026-12-12 B2 module names (intake.py approved_by, next_row, spend, store_root; plan_approval.py is_approve, queue_answers, queue_ids; user_answer.py asks_queue_item) What: helpers of the queue approval. Why: verify counts top-level names as exports. Effect: no user-facing surface beyond intake.py next and the Approve item header.
- 2026-12-12 hosts/skills/start/SKILL.md What: the Codex/Antigravity copy of /sdlc:start, rebuilt by hosts.py build. Why: the host copies must stay current. Effect: generated only.
- 2026-12-12 B3 module names (intake.py carries, done, row_of, start; ship.py queue_done) and the untouched backlog-slices.md and flow-define.md What: helpers for a queue item's start and Ship's done; the queue-item rule went into the orchestrator text only (commands/start.md and SKILL.md). Why: verify counts top-level names as exports; the flow files are size-capped and the orchestrator text is read first on every start. Effect: no new user surface beyond intake.py start/done.
- 2026-12-12 test-change tests/test_closed_loop_autopilot.py What: the calls log is read with the test case's read helper instead of a bare open(). Why: the bare open left a file handle open (ResourceWarning). Effect: same assertions.
- 2026-12-12 B4 module names (autopilot.py open_prs, queue_run, observed) What: the --queue mode's helpers. Why: verify counts top-level names as exports. Effect: the surface is autopilot.py --queue, already declared.
- 2026-12-12 B5 module names (observe.py ci_check, default_head, due, gh_json, git, issue_check, merged_prs, release_check, state_text, test_checks, the_pr, verdict, write_report, _log) What: observe.py's own functions. Why: verify counts every top-level name of a new script as an export. Effect: the surface is observe.py and /sdlc:observe, already declared.
- 2026-12-12 hosts/skills/observe/SKILL.md What: the Codex/Antigravity copy of /sdlc:observe, built by hosts.py build. Why: host copies must stay current. Effect: generated only.
- 2026-12-12 review round 1 fixes: tests/test_closed_loop_review_fixes.py What: one test per class of round 1's findings (SEC-01/02/04/06/07/08/09, H1-H3, M1-M4, L1, L3) Why: each fix test first; all 11 fail at 497825b Effect: AC-001..013 keep their tests; this file adds the review's classes
- 2026-12-12 review round 1 intake.py names add_rows add_to block canonical checked digest locked separator store_key template What: rows from a JSON file, a block command naming the feature, canonical IDs and no duplicates, approvals bound to the row's digest and a nested key, a lock file, table checks Why: SEC-01, SEC-02, SEC-07, SEC-08, H3, M3, M4, L3 Effect: queue text never on a command line; Ship marks only the row naming the feature
- 2026-12-12 review round 1 observe.py names configured_signals feature_prs holds_merge is_merged one_line recorded_prs shape What: a feature's PRs from its record or this repo's same-repo branch, the merge commit required in head, one-line evidence, signal ids only Why: H1, SEC-03, M1, SEC-09, M2, SEC-04 Effect: due/run and autopilot read one PR reader
- 2026-12-12 review round 1 plan_approval.py names forget_row intake_module queue_rows record_row What: the queue read in the session's repo, keyed as features are, with the row's digest; no queue approval from a headless session (SDLC_AUTOPILOT) Why: M3, SEC-07, SEC-02, SEC-06, L1, L7 Effect: plan approval unchanged for anyone not using the queue
- 2026-12-12 review round 1 autopilot.py name no_pr_step What: a done row with no PR found stops the queue unless the repo has no PR step; --queue errors are a JSON stop Why: H1, M5 Effect: autopilot.py FEATURE unchanged (its errors raise as before)
- 2026-12-12 test-change tests/test_closed_loop_autopilot.py What: the seeded approvals carry the row digest (intake.digest) Why: an approval now holds only for the row the owner saw (SEC-02) Effect: same expectations; AC-010 still red at Base
- 2026-12-12 review round 2 fixes: tests/test_closed_loop_review_round3.py What: one test per class of round 2's findings (R2-H1, R2-M1, R2-M2, R2-L1, R2-L3, R2-L4, SEC2-01..04) Why: each fix test first; all 7 fail at 94a9625 Effect: AC-001..013 keep their tests
- 2026-12-12 review round 2 intake.py name owns; plan_approval.py name shows; observe.py name pr_folder What: Ship's row by the status's closed grammar, done silent without a row, set refusing blocked:, a tokened lock taken over by rename; Approve counted only when the question shows the row's request, no dialog plan approval under SDLC_AUTOPILOT; recorded PRs read in their repo folder, this repo's open branch PR always counted, the workbench's own merge commit required here, events per_page=100 Why: R2-H1, R2-M1, R2-L4, R2-L3, SEC2-04, SEC2-01, SEC2-02, R2-M2, SEC2-03, R2-L1, R2-L2 Effect: non-queue users unchanged (SDLC_AUTOPILOT is set only by autopilot.py --queue)
- 2026-12-12 review round 2 fixes: tests/helpers.py What: ask_user_question takes env= for both hooks Why: the round-2 tests run a headless (SDLC_AUTOPILOT) dialog through the shared helper (test_round2_b6 forbids a copied payload) Effect: every existing caller unchanged (env defaults to none)
- 2026-12-12 review round 3 fixes: observe.py name no_remote What: in a repo git says has no remote, the queue's PR wait skips a shipped row with none recorded and observe's branch lookup gives way to the recorded PRs, so no gh call stops the queue; done's docstring says an unreadable queue is refused; stale wording in autopilot.py and CLP-FR-011 Why: R3-M1, R3-L2, round 3's fix in passing Effect: tests/test_closed_loop_review_round3.py test_a_repo_with_no_remote_runs_the_queue_without_gh (fails at e0d5bf3)
- 2026-12-12 test-change tests/test_closed_loop_review_fixes.py What: its headless dialog goes through helpers.ask_user_question(env=) Why: test_round2_b6 forbids a copied AskUserQuestion payload Effect: same assertions
- 2026-12-12 merged from origin/main 2392f7e (PR #218, #207 secrets guard), not this feature's work: hooks/hooks.json hooks/pretooluse.py hooks/secrets_guard.py hosts/hook.py tests/test_secrets_guard.py tests/test_secrets_guard_r1.py tests/test_secrets_guard_r2.py tests/test_secrets_guard_r3.py tests/test_workbench.py and names command_problem is_secret problem secrets_read secrets_under What: the owner merged #218 into main and #219 conflicted; origin/main merged into this branch (009cbd5) Why: the coordinator asked to update the branch on main; verify's drift diffs from Base 586d56a, which predates #218 Effect: none on spec 14; CHANGELOG, CONTRIBUTING and recurring-defects conflicts kept both sides

## Open questions
-
