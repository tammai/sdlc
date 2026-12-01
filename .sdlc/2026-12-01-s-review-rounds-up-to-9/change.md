# Review rounds up to 9

## Why

**Request (verbatim):** "also increate max review rounds to 9" (then "min to 0", withdrawn: the user chose to keep the minimum at 2).

Config's `review_rounds` (the last review round before the hook holds the work and asks the user) is 2 to 5. Teams that want more automatic fix-and-check rounds before being asked can now set up to 9.

**The user's words:** asked what 0 and 1 would mean (ADR 0029 ruled out a range starting below 2), the user chose "Keep min at 2".

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| Raise `MOST` in `hooks/review_rounds.py` from 5 to 9; scaffold.py's check and every message already read it | A second constant in scaffold.py | One range check for both, as ADR 0029 decided |
| Minimum stays 2 | 0 or 1 | The user's choice; round 1's findings are fixed without asking, and no review at all is `skip` |
| Amend ADR 0029's range in place (one line, dated) | A new ADR | The decision (an agent can only lower the cap) is unchanged; only the bound moves |

## Acceptance criteria

- **AC-001** Given a set-up repo, when `scaffold.py review-rounds 9` runs, then config holds 9; `10` is refused with a message naming "2 to 9".
- **AC-002** Given the user typed `/sdlc:setup review-rounds 9`, when rounds 2 to 8 fail, then edits are still allowed, and when round 9 fails, the hook holds the work.
- **AC-003** Given the user types `/sdlc:setup review-rounds 10`, then the hook says the range is 2 to 9 and grants no round.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_scaffold.py › ScaffoldTest.test_review_rounds_takes_up_to_nine | `python3 -m unittest discover -s tests -t tests -p test_scaffold.py -k test_review_rounds_takes_up_to_nine` |
| AC-002 | tests/test_review_rounds.py › ReviewRoundsTest.test_a_cap_of_nine_stops_at_round_nine | `python3 -m unittest discover -s tests -t tests -p test_review_rounds.py -k test_a_cap_of_nine_stops_at_round_nine` |
| AC-003 | tests/test_review_rounds.py › ReviewRoundsTest.test_an_out_of_range_typed_cap_is_named_not_granted | `python3 -m unittest discover -s tests -t tests -p test_review_rounds.py -k test_an_out_of_range_typed_cap_is_named_not_granted` |

## Must never break

- The agent's own edit to config can still only lower a feature's cap; a raise needs the user's typed command or a value committed before the feature's Base.
- A value outside the range (including 1, 10, a float, a string) still counts as 2.

## Out of scope

- A minimum below 2 (the user dropped it).
- The settings menu (`/sdlc:setup settings`), the next change.

## Review

No review ran: no trigger fired.
