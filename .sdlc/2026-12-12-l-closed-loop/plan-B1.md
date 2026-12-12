# Part plan: The closed loop B1

**Record:** [change.md](change.md) · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **Queue file and writer** — AC-001
   - Files: `scripts/intake.py`, `templates/queue-template.md`
   - Test first: `tests/test_closed_loop_intake.py` › IntakeQueueTest
   - Then: `add` (ids from the `Last ID:` line and every row, never reused) and `set` (listed statuses only), each through `state.write_atomic`; a link on the way to the queue is refused.
2. **Collect** — AC-002, AC-003
   - Files: `scripts/intake.py`
   - Test first: `tests/test_closed_loop_intake.py` › CollectTest
   - Then: issues via `gh issue list` (config `intake.labels`), todo `## Open`, the newest code-health report minus the ignore file, `observe.md` findings; queued keys and active features' tickets go to `skipped`.
3. **The command** — AC-004
   - Files: `commands/intake.md`, `hosts/skills/intake/SKILL.md` (built by `hosts.py build`)

## Public Surface

- command `/sdlc:intake` — AC-004
- command `intake.py` — AC-001
- config `intake.labels` — AC-002
