# 2026-12-20-m-test-lock-anchor

## Why

The user: "làm (a), ghi chỗ hở CI vào spec 04". (a) is: the trust anchor watches the state file's `## Test lock`; a new line passes (the red step only adds), a line removed or its hash changed is a notice (a headless autopilot session blocks once, as for every notice).

The test lock (spec 03 S4) keeps each M and L test file's sha256 from its red run in the state file, which the agent can write, and nothing watched that section: removing a line, or writing a weakened test's hash over it, left `verify.py` and CI nothing to compare. The flow itself never removes or rewrites a line (`state.py lock` keeps the first hash; a changed test is excused by a `test-change` deviation, not a new hash), so watching it costs no notice in a normal run. CI can't close this: it sees only the committed state file, which for a one-commit feature already holds whatever lock the agent wrote; that gap goes into spec 04's Known gaps.

## Decisions

| Decision | Chosen | Ruled out |
|---|---|---|
| What counts | each `(file, sha256)` pair `state.test_lock` reads, the one parser `verify.py` uses, so a line verify can't read (a renamed heading, a malformed line) counts as removed | a second regex in the hook: two readers drift (recurring defect "readers resolve differently") |
| Added lines | silent, folded into the anchor: the red step adds lines on every M and L run, so even a "Stricter process" message would show every build | showing additions like a stricter field: noise on every build |
| Older anchors | a record without the lock key takes the current lock as first seen, like `commands_first`; no `Process:` bump, since no field changes meaning | a migration: nothing to migrate, the lock's meaning is unchanged |
| CI (b) | not built: a Base-to-HEAD or per-commit comparison sees nothing for a feature that lands in one commit, and a presence check is beaten by writing the new hash; recorded as a Known gap in spec 04 | the user asked whether it was worth it and chose (a) alone |

## Acceptance criteria

- **AC-001** A `## Test lock` line removed after the trust anchor saw it is a notice at the next Stop naming the file; in a headless `SDLC_AUTOPILOT` session it blocks once.
- **AC-002** A locked file's hash changed in `## Test lock` is a notice naming the file.
- **AC-003** A line added to `## Test lock` (the red step) gives no notice and no message, and removing that line later is a notice.
- **AC-004** The user's reply accepts the lock as the notice showed it: the next Stop is silent.
- **AC-005** A feature whose anchor was recorded before the lock was watched takes its current lock as first seen, without a notice.
- **AC-006** A lock `verify.py` can no longer read (its heading renamed) counts as its lines removed.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_trust_anchor_lock.py › LockAnchorTest.test_a_removed_lock_line_is_a_notice | `python3 -m unittest discover -s tests -t tests -p test_trust_anchor_lock.py -k test_a_removed_lock_line_is_a_notice` |
| AC-002 | tests/test_trust_anchor_lock.py › LockAnchorTest.test_a_changed_hash_is_a_notice | `python3 -m unittest discover -s tests -t tests -p test_trust_anchor_lock.py -k test_a_changed_hash_is_a_notice` |
| AC-003 | tests/test_trust_anchor_lock.py › LockAnchorTest.test_an_added_line_is_silent_and_its_removal_shows | `python3 -m unittest discover -s tests -t tests -p test_trust_anchor_lock.py -k test_an_added_line_is_silent_and_its_removal_shows` |
| AC-004 | tests/test_trust_anchor_lock.py › LockAnchorTest.test_the_users_reply_accepts_the_lock_as_shown | `python3 -m unittest discover -s tests -t tests -p test_trust_anchor_lock.py -k test_the_users_reply_accepts_the_lock_as_shown` |
| AC-005 | tests/test_trust_anchor_lock.py › LockAnchorTest.test_an_older_anchor_takes_the_lock_as_first_seen | `python3 -m unittest discover -s tests -t tests -p test_trust_anchor_lock.py -k test_an_older_anchor_takes_the_lock_as_first_seen` |
| AC-006 | tests/test_trust_anchor_lock.py › LockAnchorTest.test_a_lock_verify_cannot_read_counts_as_removed | `python3 -m unittest discover -s tests -t tests -p test_trust_anchor_lock.py -k test_a_lock_verify_cannot_read_counts_as_removed` |

## Must never break

- Every existing trust-anchor notice and its acceptance (`tests/test_trust_anchor.py`) behaves as before.
- A normal M build (red step, a `test-change` deviation with `red --at`) raises no notice.
- The hook stays silent and exits 0 on its own error (`.claude/rules/hooks.md`).
- The watch is notice-level, as the rest of the trust anchor: its record (`.sdlc/.work/trust-anchor.json`) is agent-writable, so an agent editing it gets past it (spec 02 Known gaps).

## Out of scope

- CI checking the lock against Base or across a branch's commits (b): see Decisions; spec 04 Known gaps names the gap.
- A store for the lock the agent can't write (the control app): not asked for.

## Review

No review ran: low risk, no trigger fired; every AC red then green (verify.py). Full suite on Python 3.10: 1349 tests OK, 4 skipped.
