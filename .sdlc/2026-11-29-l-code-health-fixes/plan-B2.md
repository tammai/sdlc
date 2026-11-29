# Part plan: 2026-11-29-l-code-health-fixes B2

**Record:** `.sdlc/2026-11-29-l-code-health-fixes/change.md` · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **One backlog-table reader** — AC-003
   - Files: `scripts/backlog.py`, `scripts/state.py`, `tests/test_code_health_fixes_b2.py`
   - Test first: `set_backlog_status` and `backlog_status` take `**B1**` and `` `B2` `` rows.
   - Then: `backlog.table_rows` and `backlog.row_id`, used by `slices`, `set_backlog_status` and `backlog_status`.
2. **One stage pattern** — AC-004
   - Files: `hooks/sdlc_layout.py`, `hooks/verify_freshness.py`, `hooks/prove_budget.py`, `hooks/stuck_turn.py`, `hooks/plan_approval.py`, `hooks/trust_anchor.py`, `hooks/sdlc_review_gate.py`
   - Then: `sdlc_layout.stage_of` and `active_at`; the seven hand-written `Current: Stage` regexes call them.
3. **Stages 1-4 in the docs** — AC-005
   - Files: `skills/orchestrator/references/flow.md`, `docs/specs/02-orchestration.md`, `docs/specs/12-control-contract.md`

## Public Surface

- export `sdlc_layout.active_at` — AC-004
