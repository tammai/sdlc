# 2026-12-12-l-closed-loop
Status: active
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
Verified: 04a4afa tree feb6f680fcc9a48cbe5e9005f1ebb2ff2b781917
Slice: B5   Slice base: 04a4afa   Slice gates: none
Current: Stage 2 – Build

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [ ] 2 Build
- [ ] 3 Review   — the change file's ## Review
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

## Open questions
-
