# ADR 0047: Free-drive is what advisory mode is

- **Status:** Accepted, 2026-12-22. Amends [ADR 0030](0030-modes-and-skips.md) (what advisory mode does). Follows [ADR 0046](0046-guards-from-install-in-every-mode.md).
- **Deciders:** Tâm Mai.

## Context

Advisory mode was "the skills and agents as aids, nothing gates". The owner drives many sessions by hand, without
the flow, and wants what the flow's measurement showed to be worth having there too. The 2026-12-22 benchmark
([report](../audits/2026-12-22-quality-benchmark.md)) showed where the plugin's better code on small and medium work
comes from: naming the awkward inputs before the code. Plain Claude with that one sentence had neither of plain
Claude's two medium defects in eight runs, at about plain's cost plus a third to a half.

The owner decided (profiles spec, 2026-12-22): measure that sentence before deciding it; a failing test run refuses
the commit, with a way out; this profile replaces advisory mode instead of standing beside it.

## Decision

An advisory repo gets free-drive (`hooks/free_drive.py`), with no feature, state file or question:

1. **One sentence on each prompt the user writes** (UserPromptSubmit, as added context): if the turn changes code,
   name the damaged, malformed, empty or repeated inputs first and test each. A background task's notice gets none.
2. **A commit gate on the tests.** A `git commit` that carries a code file is denied until a full run of the root
   `commands.test` was seen passing on the code as it is. The hook only watches runs; it never runs the tests itself
   (a PreToolUse hook has 10 seconds). No test command on record: the commit passes and the log says so.
3. **One review on a sensitive diff.** A commit whose code touches `areas.sensitive` or `areas.migrations` is denied
   until a reviewer was dispatched since HEAD. One round: fixes after it need no second review.
4. **A way out:** a commit message starting `WIP` passes both gates and is logged.
5. **A summary on request:** `free_drive.py summary` counts test runs seen, commits held and let through, commits with no code file (not checked), WIP
   commits and reviews.

The mode keeps its config word, `advisory`; `scaffold.py mode free-drive` records the same. It has no hook entry of
its own: the four hooks that used to return early in an advisory repo call it.

## Consequences

- Measured through the real hook, headless, two runs on each of the two medium tasks: the sentence is in each
  session's transcript as hook context; cost $0.55 to $0.99 a run (plain Claude: $0.60 to $0.93); none of the four
  solutions has either of plain Claude's medium defects. One more live session, asked to commit, was held after a
  failing run and let through after a passing one.
- **A repo already on advisory mode gets stricter**: commits of code wait for a passing test run, and each prompt
  carries one more sentence. The changelog says so. A team that wants none of it removes `commands.test` (the gate
  then passes) or uninstalls the plugin; there is no third mode.
- Given up against the flow, knowingly: the change record, the red-first proof per criterion, drift checking, the
  test lock and the trust anchor's checks.
- Limits: the gate reads the root test command only (not a monorepo's per-package ones); a test run chained before
  the commit in one command isn't seen in time; a run piped into another command (`| tail`) has a result the hook
  can't read and doesn't count, which cost every one of the four measured sessions at least one such run.
- That a hook can tell a code-changing prompt from another was not needed: the sentence is conditional and goes on
  every prompt, at about 60 tokens a turn.
