# ADR 0050: The guided profile, for a user who doesn't read code

- **Status:** Accepted, 2026-12-23. Builds profile A of the
  [profiles draft](../specs/drafts/profiles-guided-and-free-drive.md); its three open questions were decided by the
  user on 2026-12-22 (in scope; a security high left after the closing check blocks the ship and its part is cut;
  the profile is a setup answer).
- **Deciders:** Tâm Mai.

## Context

The flow asks a developer's questions. In a headless run setup stopped 12 times with 15 technical choices before any
work, and a medium feature asked 3 more. With every question auto-answered "take the recommended option", both large
benchmark runs went to four review rounds per change: the reply approved whatever was recommended.

Nothing here was run with a real non-programmer. That session is still owed, and it is the test this profile needs.

## Decision

1. **`profile` is a config key:** `guided`, or absent for the standard profile. Setup's first question is who
   drives, in plain words, and its answer also settles the mode (guided, the full flow, or free-drive).
   `/sdlc:setup profile guided|standard` changes it.
2. **The rules reach the agent through the brief.** `brief.py` prints
   `skills/orchestrator/references/guided.md` whole at Define, as a section that holds through the change: plain
   words, no technical question, the plan's approval asked as something to try in the product, reviews unasked, a
   cross-user data test, the launch list before a first production deploy, and a last message with what to try by
   hand. Setup reads `skills/setting-up-projects/references/guided.md`: every hard stop but a tool install or a
   cost takes its recommended option, listed once at the end.
3. **Three things are held in code, since text alone loses to a busy phase:**
   - `ship.py` ignores a `no security review` deviation in a guided repo: a review that fires must have run.
   - At the review cap a guided feature is not held for the user's answer. Only another reviewer dispatch is
     denied, so no further round runs; the agent cuts or tickets what is left and ships.
   - `ship.py` refuses a guided feature whose round 1 security review failed and whose last round still fails,
     unless the waiver says the part was cut.
4. **The cap's change reads the profile at the feature's Base**, never the working config: it swaps the user's
   decision for a rule, so an edit during a feature can't switch it on.

## Consequences

- Run once live (Claude Code headless, Sonnet, an empty repo, 2026-12-23): `/sdlc:setup` with "a small to-do list
  web page … I describe what I want and try the result. I don't read code." finished in one turn with no question,
  in 78 seconds for $0.52, recorded `profile: guided`, and ended with a plain list of what it chose. The same kind of
  run stopped 12 times before (about 5 minutes, $1.63). One slip in its message: it said review rounds go on "before
  I ask you", which this profile doesn't do.
- A change run the same way in that repo (`/sdlc:start` with a two-sentence request): sized M by the agent, no
  question, code and UI reviews run unasked, committed on its branch, in 5 minutes for $1.60. Its last message had
  the four parts (what changed, how it was tested, what was not tested, steps to try with the result to expect) in
  plain words. Two slips: it opened with the flow's own "Ship · done", and it named `index.html`.
- Everything in decision 2 is instruction text. How well a model follows it, and whether a non-programmer can act on
  a "try this in the product" check, is unmeasured.
- Decision 3's cut rule is coarse: it reads round 1's security verdict, not each finding. A guided feature whose
  security review failed and whose closing check then fails on something else must still cut or fix it.
- A guided repo runs more security reviews than it would with a user who declines them, and never a third round.
- The launch list is a list the agent walks and records in `.sdlc/launch.md`. Nothing refuses a deploy without it.
- `profile` is not shown by the trust anchor when it changes. Its one loosening effect is read at Base (decision 4).

3.35.1: the session status line names the profile and its plain-words rule, because the first updates of a change are written before the brief is read (seen in the 3.35.1 smoke rerun).
