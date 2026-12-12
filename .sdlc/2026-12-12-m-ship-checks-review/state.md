# 2026-12-12-m-ship-checks-review
Status: done
Process: 3
Change: .sdlc/2026-12-12-m-ship-checks-review/change.md   (this feature's record for people)
Track: M   (sized up because: —; footprint: 7 files)
Risk: low
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-12-12
Base: dd57e16
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: dd57e16 tree cdf904bff0de6ff3837e9e2c90fedc76d8d40dea
Current: Stage 4 – Ship

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [x] 2 Build
- [ ] 3 Review   — the change file's ## Review
- [ ] 4 Ship     — PR: (Learn: knowledge, recurring-defects.md)

## How the build runs
inline: this session builds it, one part

## Handoff
-

## Tasks
1. **ship.py checks the latest review round** — AC-001 AC-002 AC-003
   - Files: `scripts/ship.py`, `tests/test_ship_review_gate.py`
2. **Review ends with Ship's call** — AC-004
   - Files: `skills/orchestrator/references/flow.md`, `skills/orchestrator/references/flow-review.md`, `skills/orchestrator/references/flow-ship.md`, `CHANGELOG.md`

## Public Surface
- none

## Test lock
- `tests/test_ship_review_gate.py` sha256:75c04b10b82c3eba9814e5ebe18b79ac0ae308f2556ac4c9bbdfe963a05048df

## Gate log
- 2026-12-12 Stage 1: pass — plan not stopped for approval: low-risk M
- 2026-12-12 Stage 2: pass — no review: no trigger fired

## Deviations
- 2026-12-12 test-change tests/test_ship_review_gate.py What: setUp through a shared ready_feature(); AC-002 (a passing review ships) moved to a must-never-break line, since it passes before the change; the two waiver tests merged into one AC (now AC-002), AC-004 renumbered AC-003. Why: the first red failed on a super() error, not the feature, and a red step can't hold a behaviour that already works. Effect: three ACs, each red for the missing check.
- 2026-12-12 tests/test_ship.py What: its setUp body moved into ready_feature(case), shared with the new test. Why: no copy of the fixture. Effect: test_ship's tests unchanged.
- 2026-12-12 scripts/ship.py check_reviews and docs/specs/02-orchestration.md What: module function check_reviews (the Decisions' check); ORC-FR-010's Review gate names it. Why: the gate Decisions names; the spec states the gate. Effect: internal function; spec line only.

## Open questions
-
