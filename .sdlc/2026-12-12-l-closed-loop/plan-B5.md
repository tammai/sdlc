# Part plan: The closed loop B5

**Record:** [change.md](change.md) · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **Due** — AC-011
   - Files: `scripts/observe.py`
   - Test first: `tests/test_closed_loop_observe.py` › test_due_lists_merged_unobserved_features
   - Then: one `gh pr list --state merged` call, matched by branch; done features without an `observed` event.
2. **Run** — AC-012
   - Files: `scripts/observe.py`, `commands/observe.md`, `hosts/skills/observe/SKILL.md`
   - Test first: `tests/test_closed_loop_observe.py` › test_run_checks_in_a_detached_worktree_and_queues_findings
   - Then: CI (merge commit, head), each Run command in a detached temporary worktree under `review_budget` (a failure rerun at the merge commit: regressed or inconclusive), `release.md`, the `gh-<n>` issue; `observe.md`, queue rows through `intake.add`, the event through `state.py log`; worktree removed in `finally`; git through `gitq`.
3. **The observed event** — AC-013
   - Files: `scripts/state.py`

## Public Surface

- command `observe.py` — AC-011
- command `/sdlc:observe` — AC-011
- config `observe.signals` — AC-012
