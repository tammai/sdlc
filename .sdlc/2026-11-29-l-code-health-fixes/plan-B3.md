# Part plan: 2026-11-29-l-code-health-fixes B3

**Record:** `.sdlc/2026-11-29-l-code-health-fixes/change.md` · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **Commit review: git calls per commit, not per feature** — AC-006
   - Files: `hooks/sdlc_review_gate.py`, `tests/test_code_health_fixes_b3.py`
   - Then: `_touched` lists the commits' paths once (`git diff-tree`); `_finished_by` runs only for a done feature whose state file the commits touched; `decide` calls `_active_features` once.
2. **Header-only state scans** — AC-007
   - Files: `hooks/sdlc_layout.py`
   - Then: `active()` reads 4 KB per state file, and the rest only of an active one.
3. **One rev-parse on a clean tree** — AC-008
   - Files: `hooks/diffstate.py`
4. **One transcript read per rule run** — AC-009
   - Files: `core/rule_engine.py` (vendored hookify: NOTICE.md lists the patch in B5)
   - Then: `_read_transcript`, cached per `evaluate_rules` run.
5. **Stepper reads newest first and remembers finished files** — AC-010
   - Files: `plugins/sdlc-stepper/hooks/register.tsx`, `plugins/sdlc-stepper/tests/stepper.test.tsx`

## Public Surface

- none
