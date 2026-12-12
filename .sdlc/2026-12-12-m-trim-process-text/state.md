# 2026-12-12-m-trim-process-text
Status: done
Process: 3
Change: .sdlc/2026-12-12-m-trim-process-text/change.md   (this feature's record for people)
Track: M   (sized up because: —; footprint: 7 files)
Risk: low
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-12-12
Base: 82f903f
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: 82f903f tree 1c21c65a0793781b738a9912ed6a963833f933e1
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
1. **Remove repeated text** — AC-001 AC-002
   - Files: `skills/orchestrator/references/flow.md`, `skills/orchestrator/references/flow-define.md`, `skills/orchestrator/references/flow-build.md`, `skills/orchestrator/references/flow-review.md`, `skills/orchestrator/references/flow-ship.md`, `skills/orchestrator/references/s-track.md`, `tests/test_process_text_size.py`, `CHANGELOG.md`

## Public Surface
- none

## Test lock
- `tests/test_process_text_size.py` sha256:c4f27297fe144b0648b44e6064f18d49c0fb2107915cb1bcffa0f40b73610ae3

## Gate log
- 2026-12-12 Stage 1: pass
- 2026-12-12 Stage 2: pass — no review: no trigger fired

## Deviations
- 2026-12-12 test-change tests/test_process_text_size.py What: caps raised to 54,000 (M flow) and 13,300 (s-track). Why: only about 5% of the text repeats; the first caps needed rules cut, which the request's code-quality priority rules out. Effect: the caps hold the trimmed size against regrowth.
- 2026-12-12 .claude/rules/skills.md What: one rule line on the size caps. Why: a rule to keep goes into the repo (CLAUDE.md). Effect: the next change raising a cap sees how.

## Open questions
-
