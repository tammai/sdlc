# 2026-12-12-m-process-platform-decisions
Status: done
Process: 3
Change: .sdlc/2026-12-12-m-process-platform-decisions/change.md   (this feature's record for people)
Track: M   (sized up because: —; footprint: 8 files)
Risk: low
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-12-12
Base: 9e635d2
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: 9e635d2 tree 7af7ede2ad4090060f02638dbc800235c590cbe4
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
1. **Define's decision** — AC-001
   - Files: `skills/orchestrator/references/flow-define.md`, `skills/orchestrator/references/s-track.md`, `tests/test_process_text_size.py`, `tests/test_process_platform_decisions.py`
2. **Review keeps to it** — AC-002
   - Files: `skills/orchestrator/references/review-brief.md`, `agents/code-reviewer.md`, `hosts/cursor/agents/code-reviewer.md`, `CHANGELOG.md`

## Public Surface
- none

## Test lock
- `tests/test_process_platform_decisions.py` sha256:a94ec919056da1a51a6bf8da69a63fd84b89d76733d52c78e87f9d2b72446f96

## Gate log
- 2026-12-12 Stage 1: pass — plan not stopped for approval: low-risk M
- 2026-12-12 Stage 2: pass — no review: no trigger fired

## Deviations
- 2026-12-12 docs/specs/03-scope-and-review.md What: SCO-FR-023 states the new rule. Why: the stale-docs audit; the spec restates review Severity. Effect: spec line only.

## Open questions
-
