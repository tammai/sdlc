# 2026-11-29-l-code-health-round-2
Status: active
Process: 3
Change: .sdlc/2026-11-29-l-code-health-round-2/change.md   (this feature's record for people)
Track: L   (sized up because: 17 findings, 9 todos and issue #157; parts; footprint: 90 files)
Risk: high   (the commit-review gate's active rule, the CI baseline gate, plan approval and guarded changes change)
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-11-29
Base: 93ad9c1
Owner: tammai.it@gmail.com
Tool: claude-code
Slice: B1   Slice base: 93ad9c1   Slice gates: none
Verified: 93ad9c1 tree 39ab04d82b8244bb54e3a5370839ea0a6d9cabf3
Current: Stage 2 – Build

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [ ] 2 Build
- [ ] 3 Review   — the change file's ## Review
- [ ] 4 Ship     — PR: (Learn: knowledge, recurring-defects.md)

## How the build runs
parts in this session, back to back (the user asked to plan all, then work through them)

## Handoff
- evidence: .sdlc/.work/code-health/2026-11-29-2.md (lane notes), .sdlc/todo.md, gh issue #157

## Tasks
1. **B1 guards** — AC-001 AC-002 AC-003
   - Files: `hooks/sdlc_layout.py`, `hooks/sdlc_review_gate.py`, `hooks/model_router.py`, `templates/project/ci/invariants.py`, `tests/test_round2_b1.py`
2. **B2 baseline** — AC-004 AC-005 AC-006
   - Files: `hooks/sdlc_scopes.py`, `scripts/ship.py`, `scripts/scaffold.py`, `scripts/doctor.py`, `hooks/trust_anchor.py`, `templates/project/ci/invariants.py`, `tests/test_round2_b2.py`
3. **B3 approval, guarded, security leftovers** — AC-007 AC-008 AC-009 AC-010
   - Files: `hooks/plan_approval.py`, `scripts/state.py`, `scripts/scaffold.py`, `hooks/guarded_changes.py`, `hooks/extensibility.py`, `hosts/hook.py`, `scripts/capabilities.py`, `scripts/ship.py`, `tests/test_round2_b3.py`
4. **B4 cleanups** — AC-011 AC-012 AC-013
   - Files: `scripts`, `hooks`, `plugins/sdlc-stepper/hooks/register.tsx`, `tests/test_round2_b4.py`
5. **B5 speed** — AC-014 AC-015
   - Files: `hooks/verify_freshness.py`, `hooks/sdlc_review_gate.py`, `hooks/read_only_watch.py`, `scripts/verify.py`, `scripts/diff_stats.py`, `scripts/prune.py`, `scripts/code_health.py`, `commands/code-health.md`, `tests/test_round2_b5.py`
6. **B6 tests** — AC-016 AC-017 AC-018
   - Files: `.github/workflows/ci.yml`, `tests/helpers.py`, `tests`, `plugins/sdlc-stepper/tests/stepper.test.tsx`
7. **B7 docs and close-out** — AC-019 AC-020
   - Files: `docs`, `README.md`, `.sdlc/todo.md`, `CHANGELOG.md`, `tests/test_round2_b7.py`

## Public Surface
- export `sdlc_layout.is_active` — AC-001
- export `sdlc_scopes.configured_baseline` — AC-004
- export `helpers.decision` — AC-017

## Test lock
- `tests/test_round2_b1.py` sha256:95723144bffa7b97181df80efe9574c3535650fc16b91f46db767271a27c8c45

## Gate log
- 2026-11-29 Stage 1: pass — plan approved by the user (Approve); approvals: document the limit; vendored subclass: note, no issue

## Deviations
- 2026-11-29 setup What: sdlc setup none (the plugin's own repo); suite on Python 3.9.6 (no 3.10 here). Why: as in earlier features. Effect: verify runs the AC tests; the suite by hand.
- 2026-11-29 test-change tests/test_round2_b1.py What: the CI fail-closed check reads the baseline_unchecked code from --json output; the baseline file is staged so CI reads it. Why: plain output prints the message only, and an untracked baseline is refused before the growth check runs.
- 2026-11-29 drift hooks/sdlc_layout.py is_active is_done base_of What: the shared Status/Base rule is three small functions (is_active, is_done, base_of) rather than is_active alone. Why: the gate also reads Status: done and Base:, and AC-001 bars any other hook from keeping its own Status or Base pattern. Effect: one rule for every hook; no behaviour change beyond AC-001's.

## Open questions
-
