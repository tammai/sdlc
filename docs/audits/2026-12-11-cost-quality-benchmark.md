# Cost and quality benchmark: sdlc, team mode and plain Claude Code

- **Date:** 2026-12-11
- **Versions:** sdlc 3.25.0 and 3.29.1 (`sdlc--v3.25.0`, `sdlc--v3.29.1`), loaded with `--plugin-dir`; Claude Code 2.1.345.
- **Method:** headless `claude -p` sessions on Sonnet, permission checks skipped, told to pick the recommended answer to every question. Each arm started from a copy of the same set-up repo (a tiny TypeScript library exporting `add`). Cost from `--output-format json`, per-phase costs from the session transcripts. Correctness from hidden vitest suites that check only what the request states. Quality from blind judges (Opus, two per packet) scoring shuffled, scrubbed diffs on correctness, robustness, scope, test quality and clarity (5 points each, 25 in all). Differences tested with an exact two-sided permutation test (5 runs against 5).
- **Arms:** `vanilla` (no plugin, no sdlc files), `sdlc` (`/sdlc:start …; track M`), `team` (the same with `"team": true`).
- **Features:** `sum(values)` that throws a `RangeError` on non-finite input; `verifySignature(payload, signature, secret)` (HMAC-SHA256, constant-time compare, false on malformed input, `Risk: high`).
- **Review:** the first draft of this audit was reviewed by four independent agents (code quality, cost and time, evidence and method, feasibility). Their corrections are folded in; [What the first draft got wrong](#what-the-first-draft-got-wrong) lists them.
- **Status:** nothing in the plugin was changed. The plan is in [Plan](#plan) and the [backlog](../backlog.md).

## Results

### 3.25.0 against 3.29.1 (sdlc arm only)

| | 3.25.0 | 3.29.1 |
|---|---|---|
| `sum`, cost per run (3 runs) | $0.90 · $0.60 · $0.62 | $0.56 · $0.63 · $0.62 |
| HMAC, cost (1 run) | $1.38 (Opus $0.25) | $1.38 (Opus $0.60) |
| Blind review-report score, HMAC (/30, 2 judges) | 20 · 15 | 28 · 28 |

The median `sum` run is $0.62 on both; three runs rule out only a change of about 30% or more. The one expensive run (3.25.0, $0.90) took a second review round after calling the out-of-scope overflow a high bug. 3.29.1's reviews of the high-risk change were judged better (its reviewers found that the tests checked the code against itself, and its round 2 verified the fix), but that is one run per version.

### sdlc, team mode and vanilla (3.29.1, 5 runs per arm)

| | vanilla | sdlc | team |
|---|---|---|---|
| `sum`: cost, mean | $0.11 | $0.60 | $1.30 |
| `sum`: wall time | 14 s | 106 s | 224 s (median; one run 1,256 s) |
| HMAC: cost, mean | $0.14 | $1.33 | $2.11 |
| HMAC: wall time, mean | 23 s | 232 s | 371 s |
| Hidden tests passed | 100% | 100% | 100% |
| Own tests, `sum` / HMAC | 7.0 / 6.6 | 5.0 / 9.6 | 11.0 / 13.2 |
| Blind code score `sum` (/25) | 22.5 | 22.8 | 23.1 |
| Blind code score HMAC (/25) | 20.6 | 21.6 (18.5–24) | 22.4 (19–23.5) |
| Runs stopped waiting for a person | 0/10 | 1/10 | 1/10 |
| Defects introduced | 0 | 1 | 0 |
| HMAC runs with unrequested rules | 0/5 | 2/5 | 2/5 |

**Cost and time** differences are large (5–19×) and significant for every pair (p ≤ 0.016).

**Quality** differences are not robust. Team against vanilla on HMAC gives p = 0.048 on the two judges' mean, but judge 1 alone gives a significant result and judge 2 alone p = 0.37; with six uncorrected comparisons none survives (Bonferroni threshold 0.008). An earlier round with other judges, on two arms, showed the same pattern: each "significant" sdlc edge came from one judge, and re-judging the same runs moved arm means by about a point, as much as the effects.

**Hidden tests** have no discriminating power: all 30 runs pass all of them, and they miss the one known defect.

### Where sdlc's cost goes (transcripts, mean of 5 runs)

| Phase | `sum` M: API calls / wall / $ | HMAC high risk: API calls / wall / $ |
|---|---|---|
| Define | 4.4 / 27 s / $0.25 | 5.0 / 47 s / $0.29 |
| Build | 4.6 / 19 s / $0.07 | 6.8 / 27 s / $0.10 |
| Review, main session | 7.2 / 48 s / $0.13 | 16.4 / 147 s / $0.31 |
| Review, agents (wall inside the row above) | 1 agent / $0.10 | 2.8 agents / $0.60 (Opus $0.51) |
| Ship | 3.2 / 10 s / $0.04 | 2.6 / 9 s / $0.04 |
| **Total** | 19.4 / 104 s / $0.60 | 30.8 / 230 s / $1.33 |

On `sum`, main-session cache writes are 46% of the cost (about $0.09 of it is Claude Code's own prompt, which vanilla pays too), cache reads 21%, main output 16%, the review agent 17%. Context per API call is about 69k tokens against vanilla's 33k. The process text the session reads (the orchestrator skill, `brief.py` output, `flow.md`, the phase files, the Review steps `state.py advance` prints) is 85k of its 101k tool-result characters. Hooks cost nothing measurable. Round-1 reviews already run in parallel. A round 2 ran in 4 of 5 HMAC runs; the one run without it cost $1.01 and 154 s, against $1.24–1.73 and 216–308 s. In 3 of 5 HMAC runs the round-1 code review was the built-in Sonnet skill, not an Opus agent. Six of ten runs had one to five Bash calls denied despite bypass mode, each costing a retry.

### What the judges saw

Without the key, both HMAC judges sorted the 15 attempts into the same three groups:

| Group | Who | Quality |
|---|---|---|
| Lean single pass: an unreachable `try/catch`, a redundant length check, expected values from the code's own `createHmac`, nothing checks the constant-time compare | all 5 vanilla | correct, weakest tests |
| Careful single pass: RFC 4231 or `openssl` vectors, a `timingSafeEqual` spy, an empty secret fails closed | sdlc and team, mixed | best |
| Hardened over review rounds: lone-surrogate or all-zero-key rejection, leftover process comments | 2 sdlc, 2 team | worst; one rejects a valid signature under a key of 65 NUL bytes |

The two best attempts came out of a failed round 1 whose finding was a test gap; the worst three came from fixes that added a rejection rule. The same lone-surrogate finding was rated a low ticket, a medium bug and a high in different runs. On `sum`, all 15 attempts are correct and differ only in tests.

## Findings

| ID | Finding | Evidence |
|---|---|---|
| BENCH-01 | Review fixes that change behaviour harden past the request; test-only fixes improve it. | The groups above. `flow-review.md` § 3 has medium and low "bugs in code this change touched" fixed without asking; reviewers framed undefined input as bugs, and one stretched an AC to "for all inputs" to make it a high. Round 2, which these fixes trigger, is the largest cost on high-risk work. |
| BENCH-02 | The test rules miss what separated the best attempts. | `templates/project/rules/tests.md` says nothing about known-answer values, covering each input class at its boundaries, or which wrong implementation a test catches. Caveat: the judges' rubric names the same things, so judge the effect by mutation score, not by these judges. |
| BENCH-03 | sdlc's main session carries about twice vanilla's context per call, most of it process text, and spends about five calls on bookkeeping. | Transcript breakdown above. |
| BENCH-04 | Reviewers' output dominates review cost and time. | Opus output is about 15k tokens per HMAC run ($0.30, 22%); reviewer wall time is output-bound (8.2k tokens took 76 s). |
| BENCH-05 | Unattended runs stop at deliberate gates. | `risk-start-3.29.1-r2` held for a `Trust anchor` reply on an AC it added; `team-hmac-r5` stopped at the review round cap. Not a Ship bug: the benchmark must answer or classify these stops. |
| BENCH-06 | Team mode costs about twice the single session, with no measured quality gain over it. | p = 0.60 (`sum`), 0.68 (HMAC); absence of evidence at n = 5. |
| BENCH-07 | Nothing measures cost or quality per release, and this benchmark can't detect quality changes. | Blinding failed (the judges sorted `sum` 15 out of 15 into the right arms, helped by `*.review.test.ts` names, process comments and a prompt asking for groups); judges scored all attempts at once on a coarse scale (exact agreement on totals 0/15 on `sum`); vanilla runs were near-clones; hidden tests didn't discriminate; `num_turns` and `duration_ms` cover only the last segment when agents run. |

## Plan

In this order; each step is measured with step 1 before the next.

1. **A decision-grade benchmark (BENCH-07), in Python.**
   - Four fixed features, sized by the plugin (not forced): one S, the HMAC one, a multi-file change in a seeded repo of about 15 files with existing tests, and a bug fix from an ambiguous request.
   - Arms: previous release, candidate, and a vanilla reference, interleaved.
   - Primary quality metric: the mutation score of each run's own tests against about 15 seeded wrong implementations per feature. Also: hidden tests with known vectors, the existing suite still green, lines changed outside the request, finished against stopped-for-a-person (from the result text), cost and tokens summed over every transcript segment, wall time.
   - Judging, secondary: normalise diffs first (rename test files, strip comments, format); pairwise forced choice, candidate against previous; two judges of different models; no "find the groups" question; report agreement, and make no call below κ 0.6.
   - Thresholds declared in advance: a median cost or time change of 15% or more; quality by mutation-score difference with a bootstrap interval and a sign test on pairwise wins.
   - Two tiers: per release, 3 runs and objective metrics only (about $15, 20 minutes); for changes aimed at cost or quality, 5 runs per cell (about $60, 60 minutes).
2. **Measure before changing:** unforced sizing (S), and a control arm of vanilla with the step 4 rules plus one fresh `/code-review`. Every headline number above comes from a forced track M.
3. **Scope rule for fixes that change behaviour (BENCH-01).** At the step where the orchestrator rates findings (`flow-review.md` § 3, `s-track.md` step 5), since the built-in `code-review` skill never reads `review-brief.md`; also `review-brief.md`'s Severity, `flow-build.md`, `agents/code-reviewer.md`, spec 03 (SCO-FR-023, SCO-FR-030) and an amendment to ADR 0023. Rule:
   > A fix that makes the code reject, or return a different result for, an input the request's own words accept is a decision, not a bug: ticket it with the reviewer's case; an unattended run takes the ticket. It stays a bug when a caller following the request gets a wrong result, a crash or a forgeable accept. A finding that reaches an AC only by reading it as "for all inputs" is a spec question, never a high. A fix that only adds or tightens a test is always made now.

   Expected: no hardening group; on high-risk work, about −$0.35 (−26%) and −75 to −150 s per avoided round 2.
4. **Test rules (BENCH-02)**, in `templates/project/rules/tests.md`:
   - at least one known-answer value per behaviour (others may be derived);
   - each input class the request names, first and last, in one table rather than one test each;
   - for each requirement, name the plausible wrong implementation the test kills;
   - a fix that adds a rejection also tests that the nearest valid input is still accepted;
   - an exception to "mock only at system boundaries" for a property the request demands that no output shows (such as a constant-time compare);
   - no round or finding ids in tests.

   And in the code-style rule (`tests.md` loads only for test files): no defensive code that can't run.
5. **Cost cuts, each measured:**
   - cap reviewer output (about −$0.12 to −0.15 and −20 to −30 s per round);
   - round 2 verifies only round 1's fixes, with a short brief (about −$0.10 to −0.20 and −30 to −50 s when it runs);
   - fold the bookkeeping calls into single `state.py` and `verify.py` calls (about −20% wall time, −8% cost);
   - halve the process text (`flow-define.md` 18.5k, the Review steps 18.5k, `brief.py` output 13k characters; about −10% cost);
   - find why Bash calls are denied under bypass mode;
   - check whether the main session's cache TTL can be shorter (about −$0.10 to −0.13 a run if so).
6. **Document team mode's cost** in setup and the docs; don't restrict it on five toy runs.

Dropped from the first draft: a merged code-and-security reviewer (at most $0.10 saved, no wall time since round 1 is already parallel, and it removes the independent Opus review); a Stop block for Ship (the runs it targeted were waiting at deliberate gates, and it could deadlock against the round cap).

Expected after steps 3–5 (unmeasured): high-risk feature from $1.33 and 230 s to about $0.80–0.90 and 130–150 s; `sum` from $0.60 and 104 s to about $0.45 and 75 s; quality equal or better.

## What the first draft got wrong

- BENCH-05 called the two stopped runs a Ship bug; they were waiting at deliberate gates.
- BENCH-03 said context per turn was similar; it is about twice vanilla's, and cache reads are a fifth of the cost, not most of it. It quoted 0.16M vanilla cache reads; the vanilla mean is 0.11M (0.16M was the plain prompt with the plugin loaded).
- The quality results were presented as significant; each came from one judge, and the blinding failed.
- It said every 3.29.1 HMAC review ran as an Opus agent; in 3 of 5 runs round 1's code review was the built-in Sonnet skill.
- It expected track S to skip Review for `sum`; a new export fires a code review on S too.
- It proposed merging the reviewers and blocking Stop before Ship; both are dropped above.

## Not measured yet

Track S; vanilla with the rules plus one review; interactive use; larger multi-file features; other stacks. The scripts, hidden tests, verdicts and per-run data are in [2026-12-11-cost-quality-benchmark/](2026-12-11-cost-quality-benchmark/README.md).

## Outcome (2026-12-12)

| Finding | What was done |
|---|---|
| BENCH-01 | A review fix stays inside the request: a fix that would change the result for input the request accepts is a ticket (#210, ADR 0023 §6). From round 2, only a test or a local fix lands without another round (#211, ADR 0023 §7). |
| BENCH-02 | The test rule asks for a known-answer value per behaviour, both ends of each input class and the wrong implementation each test kills (#209). |
| BENCH-03 | The Review budget hook no longer costs a retry per call and lets bookkeeping and short reads chain (#213). Repeated process text was trimmed by about 5%, with size caps against regrowth (#214). Review goes straight to Ship, whose script now checks the review verdicts (#215). |
| BENCH-04 | Not done: capping reviewer output would cost findings, and code quality comes first. |
| BENCH-05 | Not done: the gates that stopped unattended runs are deliberate. |
| BENCH-06 | Team mode's cost is documented where it is offered and configured; it stays available (#212). |
| BENCH-07 | Built, then dropped unmerged (#208): improving the plugin came first, and a benchmark run costs more than these changes needed. |
