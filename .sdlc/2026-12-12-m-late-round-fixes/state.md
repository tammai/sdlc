# 2026-12-12-m-late-round-fixes
Status: done
Process: 3
Change: .sdlc/2026-12-12-m-late-round-fixes/change.md   (this feature's record for people)
Track: M   (sized up because: —; footprint: 6 files)
Risk: low
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-12-12
Base: 48ecbcd
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: 48ecbcd tree cb9aee65e0f69b1149e6c341aff2db88492c9168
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
1. **Late-round rule in flow, brief, S track** — AC-001 AC-002 AC-003
   - Files: `skills/orchestrator/references/flow-review.md`, `skills/orchestrator/references/review-brief.md`, `skills/orchestrator/references/s-track.md`, `tests/test_late_round_fixes.py`
2. **Spec, ADR, changelog** — AC-004
   - Files: `docs/specs/03-scope-and-review.md`, `docs/adr/0023-two-review-rounds.md`, `CHANGELOG.md`

## Public Surface
- none

## Test lock
- `tests/test_late_round_fixes.py` sha256:762bd37495c2bbbeca2f820fd9d52cd4963ff715d9d73d8b4f857462f7de33e5

## Gate log
- 2026-12-12 Stage 1: pass
- 2026-12-12 Stage 2: pass — no review: no trigger fired

## Deviations
- 2026-12-12 test-change tests/test_late_round_fixes.py What: AC-003's phrase matches the sentence's capital A and names the whole clause. Why: the test looked for a lower-case phrase the sentence starts with. Effect: same check.

## Open questions
-
