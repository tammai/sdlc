# 2026-12-20-m-test-lock-anchor
Status: done
Process: 3
Change: .sdlc/2026-12-20-m-test-lock-anchor/change.md   (this feature's record for people)
Track: M   (sized up because: —; footprint: 6 files)
Risk: low
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-12-20
Base: c4085b4d
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: c4085b4d tree 6c2ab95c0561a2975ca7f6154d18394fc4b4f6bc
Current: Stage 4 – Ship

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [x] 2 Build
- [ ] 3 Review   — the change file's ## Review
- [ ] 4 Ship     — PR: (Learn: knowledge, recurring-defects.md)

## How the build runs
inline: this session builds it, one part

## Handoff
- check() in hooks/trust_anchor.py:128 anchors each watched value with setdefault and records *_seen; accept() at :442 copies *_seen to the accepted key
- state.test_lock (scripts/state.py:132) is verify.py's lock reader: import it from scripts/ lazily, as plan_approval.py:149 does

## Tasks
1. **Watch ## Test lock in the trust anchor** — AC-001 AC-002 AC-003 AC-004 AC-005 AC-006
   - Files: `hooks/trust_anchor.py`, `tests/test_trust_anchor_lock.py`
2. **Specs, wiki and changelog** — AC-001
   - Files: `docs/specs/02-orchestration.md`, `docs/specs/04-verification.md`, `CHANGELOG.md`

## Public Surface
- none

## Test lock
- `tests/test_trust_anchor_lock.py` sha256:2e8651358c2207bedd6850930ad4960c18f86aa94d6e70a4bd6d9d0f4171a1b5

## Gate log
- 2026-12-20 Stage 1: pass — plan not stopped for approval: low-risk M
- 2026-12-20 Stage 2: pass — no review: no trigger fired

## Deviations
- 2026-12-20 What: run with setup none. Why: this plugin repo has no .sdlc/config.json; every earlier feature here ran the same way. Effect: config-driven checks use defaults.
- 2026-12-20 docs/wiki/Shipping-and-gates.md, docs/wiki/Verification.md What: the trust anchor's table and the test lock's paragraph name the new notice. Why: the stale-docs audit. Effect: docs only.
- 2026-12-20 hooks/trust_anchor.py What: a new module-level function test_lock. Why: the hook's own reader around state.test_lock; nothing else imports it. Effect: none outside the hook.
- 2026-12-20 docs/wiki/Limitations.md What: a bullet on the test lock's notice-level protection and the CI gap. Why: the stale-docs audit; user-facing limits live there. Effect: docs only.
- 2026-12-20 hooks/trust_anchor.py What: the reader is _lock_entries, private (the earlier line's test_lock was renamed). Why: verify counts a public name as surface; only this hook calls it. Effect: none.

## Open questions
-
