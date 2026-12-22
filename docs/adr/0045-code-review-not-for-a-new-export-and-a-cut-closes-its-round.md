# ADR 0045: A new export alone fires no code review, and a cut that only removes code closes its round

- **Status:** Accepted, 2026-12-22. Follows [ADR 0044](0044-quality-first-failure-modes-and-one-closing-reviewer.md).
- **Deciders:** Tâm Mai.

## Context

ADR 0044 put the best code first, then time and tokens. Its own measurement
([benchmark](../audits/2026-12-22-quality-benchmark.md)) left two costs that bought no measured quality:

- On the two medium tasks, a code review fired only because `## Public Surface` wasn't `- none`: the change had added
  a function. Those runs cost $2.01 and $3.39 against $0.98 to $1.77 without a review, and the reviews found no bug
  rated high.
- On the large security task, a `Cut scope` answer at the review cap always granted a further round, also when the
  cut only removed code.

## Decision

1. **The code review's Public Surface trigger reads what the entry is.** It fires when the section lists more than
   new exports: an export whose name the code at `Base` already held (callers depend on it), or any other kind (an
   endpoint, command, config, env or dependency). A brand-new export alone fires nothing. `state.py advance <f> 4`
   from Build applies the same rule (`new_export`); when git can't read `Base`, the review stays owed. The other
   triggers are unchanged: a large diff, L, `Risk: high`, a crash or concurrency failure mode.
2. **A scope cut that only removes code needs no further round.** The tests and the drift check (`verify.py`) close
   it, and a `waived round <N>: <ids> — cut` deviation records the user's answer. A high the cut leaves, or code that
   stays and was changed for the cut, is still checked by the round the answer granted.

## Consequences

Measured the same day on the same tasks, two runs each, blind-judged with the earlier judges' probes:

- **Medium tasks:** three of the four runs ran no review; the fourth changed an existing command's output and its
  review fired. Cost $0.90 to $2.20 (the lock task $1.38 and $1.45, against $3.39 with a review). None of the four
  solutions has either medium defect found in plain Claude's. Two have one medium defect each that the code before
  the change and the maintainers' fix share. The one reviewed solution has more low defects than its unreviewed twin.
- **Large task:** 25 and 35 guard holes on the judge's probes (ADR 0044's runs: 27 and 49; plain Claude: 34 and 73),
  at $14.96 and $15.81 (ADR 0044's: $13.60 and $17.18). The cut rule was used once in each run; the other rounds
  followed cuts that rewrote code that stays. It saved about one reviewer run in each, inside the cost spread.
- The large task is still about 4 to 5 times plain Claude's cost and 3 to 4 times its wall time. What is left is
  review rounds that each found real leaks; no further cut is taken without a measurement showing the same quality.
- Two runs per cell: the direction is consistent, the sizes are not precise.
