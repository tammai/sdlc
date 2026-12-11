# ADR 0040: Each model tier is config, Review's command budget is config, and each M and L phase is a file of its own

- **Status:** Accepted, 2026-12-11. Amends [ADR 0011](0011-track-cost.md) (fixed model tiers), [ADR 0012](0012-enforced-prove-budget.md) (the fixed 120 s) and [ADR 0030](0030-modes-and-skips.md) (one more relaxing change the trust anchor shows).
- **Deciders:** Tâm Mai.

## Context

The process (Define, the red step, the test lock, verify, the reviews, the stops) is what sdlc guarantees, and its
hooks and scripts check it. Three things around it held the model back without adding to that guarantee:

- **The model router fixed each tier.** Every review ran on `opus` and everything else on `sonnet`, `fable` only by
  `Top model: fable` in every active state file, and every dispatch had to name a model, read-only searches
  included. A repo that wants every review on its strongest model, or its builder on the session's model, had no
  way to say so.
- **Review's command budget was a constant**, 120 s. A project whose checks (an e2e run, a slow type check) take
  longer could only run them in Build.
- **`flow.md` was 52 KB**: every phase's steps, read whole at the start of every M and L feature and again after
  every `/clear` or compaction, though a phase needs only its own steps. The team-mode agents already read one
  section of it.

## Decision

1. **Config `models`** (`/sdlc:setup models top=… standard=…`, `scaffold.py models`): `top` (`opus` default,
   `fable`, `session`) for every review agent and team mode's analyst; `standard` (`sonnet` default, `opus`,
   `fable`, `session`) for every other dispatch, team mode's builder and releaser included.
   - A named model is the tier's floor: the router denies a dispatch below it. `session` dispatches without a
     model, so the subagent runs on the session's; the router can't see that model, so it checks no floor then,
     and a named model keeps the default floor.
   - `fable` in either tier is the user's choice of Fable, as `Top model: fable` in every active state file still is.
     `session` isn't: a session on Fable reaches it only through a dispatch with no model.
   - Read-only agents (Explore, Plan, `code-explorer`, `claude-code-guide`) may omit the model and run on the
     session's. `haiku` stays denied everywhere.
   - Raising a tier costs more but checks no less, so the trust anchor doesn't show it; the defaults are unchanged.
2. **Config `review_budget`** (`/sdlc:setup review-budget <s>`, `scaffold.py review-budget`), 30 to 590 seconds,
   default 120. A shorter budget counts at once. A longer one relaxes Review's budget, so it counts only once the
   trust anchor has shown it and the user replied, the same rule as `approval` and `guards`. Monitor and background
   runs stay denied in Review: the budget is still one bounded run, not a wait.
3. **`flow.md` keeps Turns, Rules (Models among them) and a Phases table**; each phase's steps move to
   `flow-define.md`, `flow-build.md`, `flow-review.md` and `flow-ship.md`, unchanged but for their references to
   one another, which name the file. A phase's file is read when it starts (resuming: the one `Current:` names).
   `state.py advance` prints the next one as `read` on an M or L feature, so the move to it is named by a script
   the phase already calls, not only by text. S still reads `s-track.md` alone.

## Consequences

- Out of the box nothing gets weaker: the defaults are today's tiers and budget, and every gate stays.
- A repo can put every review on Fable, or run its build and reviews on the session's model, with one setting.
- An M or L feature reads about 6 KB of Turns and Rules plus one phase file (5 to 18 KB) at a time instead of 52 KB.
  Define's last turn runs Build step 1, so Build's file is read before it; Review's end writes Learn, so Ship's
  file is read before `advance 4`. The Phases table says so.
- An agent can still write `models` into config by hand; it shows in the diff and the session status line. A longer
  `review_budget` written by hand counts only after the user's reply.
