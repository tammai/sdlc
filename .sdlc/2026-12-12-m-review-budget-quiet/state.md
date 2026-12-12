# 2026-12-12-m-review-budget-quiet
Status: done
Process: 3
Change: .sdlc/2026-12-12-m-review-budget-quiet/change.md   (this feature's record for people)
Track: M   (sized up because: —; footprint: 5 files)
Risk: low
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-12-12
Base: 81960d0
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: 81960d0 tree dfde57ba291e16266f167641d2e722cfda357245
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
1. **Quiet, narrower budget hook** — AC-001 AC-002 AC-003 AC-004
   - Files: `hooks/prove_budget.py`, `tests/test_prove_budget_quiet.py`, `tests/test_prove_budget.py`, `CHANGELOG.md`, `docs/wiki/Hooks.md`

## Public Surface
- none

## Test lock
- `tests/test_prove_budget_quiet.py` sha256:dc128df62f2a9a8e6dafded7f765f602799262a1b6d774973021654bb030d065

## Gate log
- 2026-12-12 Stage 1: pass
- 2026-12-12 Stage 2: pass — no review: no trigger fired

## Deviations
- 2026-12-12 hooks/prove_budget.py internals What: module-level names already_bounded is_plugin_script BOOKKEEPING SED_RANGE. Why: the bound check and the plugin-script check the Decisions name. Effect: hook internals; no public surface.

## Open questions
-
