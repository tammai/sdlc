# ADR 0044: Quality first: failure modes on every track, one closing reviewer

- **Status:** Proposed, 2026-12-22. Would amend [ADR 0020](0020-sdlc-2-slim-process-core.md) (the goal) and
  [ADR 0040](0040-model-tiers-budget-and-phase-files.md) (the size cap's use).
- **Deciders:** Tâm Mai.

## Context

ADR 0020 set the plugin's goal as process value, with code quality only "no worse" than plain Claude. The owner now
asks for the best code first, then the least time and tokens.

Measured on 2026-12-22: five real fixes from this repo's history, replayed from the commit before each, on Sonnet at
high effort, two runs per arm. Each result was scored on the fix's own tests (hidden from the run), the full suite, and
a blind judge that reproduced defects in each solution without knowing which arm wrote it.

- Hidden tests and the suite passed in every finished run of every arm: they don't tell the arms apart.
- On the four small and medium tasks, plain Claude cost $0.34 to $0.93 and the plugin $0.61 to $1.77.
- The judges found one repeatable difference. Where the plugin wrote a full change file (track M), its plan named the
  awkward inputs first (a damaged record, a malformed label) as criteria with tests; plain Claude missed those cases
  in three of four runs (a hook silenced by a damaged record, twice; a crash on a malformed label). No review ran in
  those plugin runs: the gain came from Define. Track S, whose change file had no such prompt, showed no gain.
- On the large security task the plugin cost about $22 to $24 and 69 to 81 minutes against plain's $2.66 to $3.97 and
  19 to 27 minutes. Its two solutions ranked first and fourth of six; plain's second and sixth. Round 1 of its review
  found real leaks. Rounds 2 to 4 ran two top-tier reviewers each, and the run's own record says every high from round
  2 on came from the round before's fix.
- The round cap didn't hold: Claude Code fires `UserPromptSubmit` when a background command ends (checked live on
  2.1.354), and the review-rounds hook and the trust anchor took that as the user's reply.

## Decision

1. **The goal is the best code first, then time and tokens.** A step stays when a measurement shows it improves the
   code, or holds it at lower cost; the benchmark above is the measure.
2. **Track S names the failure modes too.** Before its criteria, an S change names the damaged, malformed, empty or
   repeated inputs the code will meet where it reads a file, a record or outside data; each that applies is a
   criterion with its test. The S text stays under its cap by cutting words elsewhere.
3. **One closing reviewer.** From round 2, one `sdlc:code-reviewer` run checks the fixes for every failed code or
   security review, with the security section and report in its prompt. A failed UI review still reruns itself.
4. **A prompt the harness wrote is not the user's reply.** `user_answer.from_user` is false for a prompt starting
   `<task-notification>`; the review-rounds hook grants nothing on it and the trust anchor neither tells nor accepts.
5. **`verify.py` says when it had no test command** (`no_test_command`), on every run.

## Consequences

- One run per task of the changed plugin, judged blind against the earlier plain and plugin runs: first on the router
  and labels tasks, level with the best on the other two; none of the defects found earlier in either arm. Cost $0.67
  to $1.28, about what the plugin cost before, and 1.1 to 2.8 times plain Claude.
- Not measured: decision 3 on a large risky task (one such run costs about $20), and more than one run of the changed
  plugin per task. Run-to-run spread inside one arm was as large as the gap between arms on the security task.
- Not changed, though the audit found them: `state.py advance` and `set Status done` take a failing verify (Ship's
  `ship.py` is the stop), and the trust anchor gives no notice when a failing run in Review is followed by a move to
  Ship. They are in [the backlog](../backlog.md).
- A user who answers "go on" at each `Review cap` question still gets a round per answer; what changed is that only
  their answer counts, and each later round costs one reviewer.
