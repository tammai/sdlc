# Part plan: The closed loop B2

**Record:** [change.md](change.md) · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **The owner's approval of a row** — AC-005
   - Files: `hooks/plan_approval.py`, `hooks/user_answer.py`
   - Test first: `tests/test_closed_loop_approval.py` › test_only_the_owners_answer_approves_a_queue_item
   - Then: `Approve item` questions of a recorded call, each read by its own text, record or take back `Q-<n>` in the plan-approval store; typed `approve Q-<n>` records it (and only it); `user_answer.py` records a call holding that header even with no feature active.
2. **next and set approved read the store** — AC-006
   - Files: `scripts/intake.py`, `commands/intake.md`
   - Test first: `tests/test_closed_loop_approval.py` › test_next_and_set_approved_read_the_store
3. **No-queue regression** — Must never break
   - Files: `tests/test_closed_loop_regression.py`

## Public Surface

- command `intake.py next` — AC-006
