# Part plan: The closed loop B3

**Record:** [change.md](change.md) · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **Start a row** — AC-007
   - Files: `scripts/intake.py`
   - Test first: `tests/test_closed_loop_start.py` › test_start_needs_an_approved_row_and_spends_it
   - Then: `intake.py start Q-<n> <feature>` needs status `approved` and the store's key, a name carrying `q<n>` (or the row's `gh-<n>`); writes `started: <feature>` and spends the key.
2. **The orchestrator's queue item** — AC-008
   - Files: `commands/start.md`, `skills/orchestrator/SKILL.md`, `hosts/skills/start/SKILL.md`
   - Then: one paragraph, only for a request that is exactly `Q-<n>`; `--autopilot` blocks the row instead of asking.
3. **Ship marks the row done** — AC-009
   - Files: `scripts/ship.py`, `scripts/intake.py`
   - Test first: `tests/test_closed_loop_start.py` › test_ship_marks_the_row_done; regression in `tests/test_closed_loop_regression.py` (no queue, or no row: no output, no write).

## Public Surface

- command `intake.py start` — AC-007
- command `intake.py done` — AC-009
