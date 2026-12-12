# Part plan: The closed loop B4

**Record:** [change.md](change.md) · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **autopilot.py --queue** — AC-010
   - Files: `scripts/autopilot.py`
   - Test first: `tests/test_closed_loop_autopilot.py` › test_runs_items_one_at_a_time_and_stops_for_each_reason
   - Then: a new mode beside FEATURE (one of the two, else usage): before each item, a trust-anchor notice, an active feature or a `done:` row's open PR (gh, fail closed) stops it; `intake.next_row` picks the item; only a `Q-<n>` reaches `claude -p`; after the run a row still `approved` or `blocked:` stops it. Exit 0 only when no approved row is left.
2. **No-queue regression** — Must never break
   - Files: `tests/test_closed_loop_regression.py` (`autopilot.py FEATURE` on a backlog, and the bare-call usage error, as on main)

## Public Surface

- command `autopilot.py --queue` — AC-010
