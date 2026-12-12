# Ship checks Review's verdicts and moves to Ship itself

## Why

Review's gate ("every chosen review's latest report ends `VERDICT: PASS`, or the user waived its round") was held only by the agent's own `state.py advance <f> 4 --gate pass` call: neither `advance 4` nor `ship.py` reads the reports, and the review-rounds hook stops work only after the last round fails, so a round-1 FAIL could ship. That separate call also costs a turn in every reviewed M or L feature, since Review's command budget refuses it chained with Ship's call. The user asked whether to fold it into `ship.py`, was told the gate isn't checked by any script, and chose: "ok làm luôn đi" (to the proposal: `ship.py` checks the verdicts, and the separate `advance 4` goes).

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| `ship.py` refuses, before anything moves, while the latest round's review reports in `.sdlc/.work/findings/<feature>/` have a verdict that isn't PASS and the state file has no `waived round <N>` deviation for that round, at any stage | checking only from Stage 3 | an S change reviews in Build (Stage 2) and ships from there |
| The check reuses the trust anchor's own reading of reports and waivers (`trust_anchor.failed_verdicts`, `waived`) | a second parser in `ship.py` | one reading of what passes, the same the trust anchor and the round cap use |
| No reports means nothing to check | refusing a Review with no reports | the gate log and `## Review` already record when no review ran; a missing report is the trust anchor's to show |
| Review's end runs Ship's one call straight from Stage 3; `ship.py` moves the feature to Stage 4 as it does from Build | keeping `advance 4` as an optional step | one move, one place it is checked |

## Acceptance criteria

- **AC-001** `ship.py` refuses, with code `review_not_passed` naming the failing report, when the latest round has a report whose verdict isn't PASS (or has none), from Review or Build, and moves nothing.
- **AC-002** A `waived round <N>` deviation for the latest round lets it ship; one for another round doesn't.
- **AC-003** The M flow's Review ends with Ship's call, with no separate `advance <f> 4`, and Review and Ship say `ship.py` refuses a failing latest round.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_ship_review_gate.py › test_a_failing_latest_review_verdict_is_refused_and_moves_nothing | `python3 -m unittest discover -s tests -t tests -p test_ship_review_gate.py -k test_a_failing_latest_review_verdict_is_refused_and_moves_nothing` |
| AC-002 | tests/test_ship_review_gate.py › test_only_a_waiver_of_the_latest_round_ships | `python3 -m unittest discover -s tests -t tests -p test_ship_review_gate.py -k test_only_a_waiver_of_the_latest_round_ships` |
| AC-003 | tests/test_ship_review_gate.py › test_review_moves_to_ship_through_ships_own_call | `python3 -m unittest discover -s tests -t tests -p test_ship_review_gate.py -k test_review_moves_to_ship_through_ships_own_call` |

## Must never break

- A refusal leaves the state file, the branch and the index as they were.
- A change no review ran on (no reports) ships as before, and a latest round that passes ships straight from Review to Stage 4 with an earlier failed round left in the folder (`test_a_passing_review_ships_straight_from_review`).
- The review-rounds hook and the trust anchor read reports and waivers as before.
- The check reads files the agent can write: best effort against the agent, like the trust anchor's own.

## Review

No review ran: low risk, no trigger fired; every AC red then green (verify.py), the reworked tests re-run red at Base. Full suite on Python 3.10: 1188 tests OK (4 skipped).
