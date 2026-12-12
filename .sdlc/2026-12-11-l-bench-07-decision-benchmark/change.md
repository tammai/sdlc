# BENCH-07: a decision-grade benchmark, in Python

## Why

**Request (verbatim):** "Start backlog item 1 from docs/backlog.md: BENCH-07, a decision-grade benchmark in Python" — backlog item 1: "**BENCH-07: a decision-grade benchmark, in Python.** Four features sized by the plugin; previous release, candidate and vanilla; mutation score of each run's own tests as the primary quality metric; cost summed over transcript segments; stops at gates classified apart from failures; normalised, pairwise judging by two models. A cheap tier per release (3 runs, objective metrics, about $15) and a full tier for cost or quality work (5 runs per cell, about $60)."

The spec is [the audit's Plan step 1](../../docs/audits/2026-12-11-cost-quality-benchmark.md#plan) and its finding BENCH-07: nothing measures cost or quality per release, and the 2026-12-11 harness could not detect a quality change (the blinding failed, judges scored everything at once on a coarse scale, hidden tests passed every run, and `num_turns`/`duration_ms` covered only the last transcript segment). Every later backlog item (BENCH-01 to BENCH-06) is to be measured with this benchmark before the next one starts, so it comes first. It serves the plugin's maintainer: before a release, or after a change aimed at cost or quality, one command answers "did the candidate get cheaper, faster or better than the last release, and by enough to matter?", with a "no call" when the data can't say.

**The user's words:** "start" (after being offered BENCH-07 or a docs PR). Open points were settled with recommended answers, marked `[recommended]` below, for the approval.

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| A maintainer tool in a new top-level `bench/`, stdlib-only Python 3.9+, tests in `tests/test_bench_*.py` in the normal suite `[recommended]` | inside `scripts/` (ships to users); keeping it under `docs/audits/` | `.github/dist-allowlist.txt` keeps only what installs need, so `bench/` never ships; the audit's folder stays the record of that run, as it ran |
| Seeded repos stay TypeScript + vitest + pnpm, like the audit's `add` library `[recommended]` | Python seeded repos | the two audit features and their hidden tests carry over, and results stay comparable with the audit; node and pnpm are needed only for real runs, never for the suite |
| Mutation by **whole-tree swap**: each feature ships a reference implementation and ~15 wrong ones (each the reference with one plausible defect); for each, the run's non-test source files (the feature's `impl` globs) are replaced by it and the run's **own** tests are run; a failing suite kills it | mutating each run's own code with a tool (Stryker) | runs write different code, so tool mutants are not comparable across runs or arms; a fixed set of wrong implementations measures the same thing in every run: which plausible mistakes the run's tests would catch |
| Calibration first: the reference swapped in must pass the run's own tests, else the run's score is `n/a (tests coupled to its own code)`, counted and reported, never a zero | scoring such runs 0 | a test of an internal helper isn't a weak test; the n/a rate is itself reported per arm |
| Every mutant must fail at least one hidden test (`bench.py check-features`) | trusting the mutant list | a mutant the request allows is not wrong, and killing it would reward over-strict tests (the hardening BENCH-01 is about) |
| The four features: `sum` (S-sized), `verifySignature` HMAC (the audit's, high risk), a multi-file change and a bug fix from an ambiguous request, both in one seeded ~15-file `shop` repo with existing tests `[recommended]` | four separate seeded repos | one larger repo gives both the multi-file feature and a realistic bug, and halves the fixture upkeep |
| Sized by the plugin: the prompt is `/sdlc:start <request>` with no track; vanilla gets the request alone | forcing `track M` (the audit) | the audit's headline numbers all came from a forced M; unforced sizing is what users get |
| Arms: previous release, candidate, vanilla; previous and candidate are git refs exported with `git archive` into the run area and loaded with `--plugin-dir`; sdlc arms start from the seeded repo set up once per version (one headless `/sdlc:setup`, cached by version and repo hash, its cost recorded apart) | setting up inside every run | setup cost isn't the feature's cost, and one cached setup keeps arms identical at the start |
| Interleaved schedule: each round holds every feature × arm once, shuffled with a recorded seed; `--jobs` runs (default 2) in parallel | arm by arm | time-of-day and rate-limit drift hit every arm alike |
| Cost from **every transcript segment**: the run's session id from `claude -p --output-format json` finds its main transcript and its `subagents/` files; cost = tokens × a dated `bench/prices.json`; the result JSON's figure is kept beside it as a check | `total_cost_usd`/`num_turns` alone | they cover the last segment only when agents ran (BENCH-07) |
| Each run classified `finished`, `stopped` (waiting for a person: a trust anchor, the review cap, a plan approval, a question; named) or `failed` (error, timeout, nothing committed), from the result text, the run's state file and git | one success flag | BENCH-05: a deliberate gate is not a failure; answering gates is backlog item 7, not this |
| Statistics: cost and wall time judged by the median change against the previous release, a call only past the pre-declared ±15%; mutation score by the difference of means with a seeded bootstrap 95% interval, a call only when it excludes 0; judged quality by a sign test on pairwise wins; all thresholds in a committed `bench/thresholds.json` whose blob hash the report prints | thresholds chosen after seeing data | declared in advance, per the plan |
| Judging (full tier only): candidate against previous, same feature and run index, one pair at a time, forced choice; diffs normalised first (test files renamed `test_1.ts`…, comments stripped, AC, finding and round ids and feature names scrubbed); A/B order randomised; two judges, Opus and Sonnet through `claude -p` `[recommended]`; Cohen's κ reported, no judged-quality call below 0.6 | the audit's "score all 15 at once" and "find the groups"; a non-Anthropic second judge | the plan's fixes for the failed blinding; only the `claude` CLI is assumed on the machine |
| Tiers: `--tier release` = 3 runs per cell, objective metrics, no judges (about $15); `--tier full` = 5 runs per cell and judges (about $60) | one size | per the plan |
| A real run needs `--yes` after the printed estimate; `--max-cost` stops scheduling new runs once the spend passes it; finished runs are recorded one line each, so a rerun resumes | none | a benchmark costs real money and hours |
| Built in five parts (backlog) | one part | about 25 files of code and fixtures, too much for one session's context |
| Scope cut at the review cap (round 3, the user's choice): a resume kills a `claude` left running by a dead `bench.py` (its recorded process group) on POSIX only; on Windows the record is removed and the orphan left alone. Todo: a Windows check of the process's creation time (`GetProcessTimes` through `ctypes`) before any kill | `taskkill /F /T` on the recorded pid (round 2's fix) | Windows reuses pids quickly, so a stale record could force-kill an unrelated tree (the user's editor or terminal, unsaved work lost); leaving an orphan costs money, never someone else's data |
| Scope cut at the review cap (round 4, the user's choice): `procs.run` waits in one `communicate()` call again; only `procs.wait` (no stdin) waits in slices. A run or setup folder a resume can't remove (a live Windows orphan holds it) is a `bench:` error naming it, exit 2 | sliced `communicate()` (round 3's fix) | slicing dropped the rest of a large stdin input on POSIX, hanging judge calls until their timeout; a todo feeds input from a temporary file so slicing can return |

The design: `bench/bench.py` is the CLI (`plan`, `run`, `score`, `judge`, `report`, `check-features`). Modules: `schedule.py` (arms, rounds, seed, estimate), `runner.py` (repo copies, setup cache, the `claude -p` call, `runs.jsonl`), `transcripts.py` (segments, tokens, cost), `outcome.py` (classification), `mutation.py` and `metrics.py` (quality), `stats.py`, `judge.py`, `report.py`. Data: `bench/features/<name>/` holds `feature.json` (request, impl globs, test command, hidden test, request paths), `repo/` (or a reference to the shared `shop` repo), `reference/`, `mutants/<nn-name>/`, `hidden/`; plus `bench/prices.json` and `bench/thresholds.json`. A run area (default `$TMPDIR/sdlc-bench/<id>/`, `--out` to choose) holds the repo copies, raw output, `runs.jsonl`, `scores.jsonl`, `judgments.jsonl`, `results.json` and `report.md`. Untouched: the plugin's own code, and the audit's folder. `docs/runbook.md` gets the procedure (release tier before each release).

**Proposals not asked for:** none.

## Acceptance criteria

- **AC-001** Plan §1 arms, tiers: `bench.py plan --previous <ref> --candidate <ref> --tier release` prints 4 features × 3 arms × 3 runs = 36 runs in rounds that each hold every feature × arm once, the same order for the same `--seed`, and a cost estimate; `--tier full` gives 5 runs and marks judging on.
- **AC-002** `bench.py run` without `--yes` starts no run and prints the estimate; with it, each run gets its own copy of the feature's repo and calls `claude -p` with `--plugin-dir` for sdlc arms and none for vanilla, and appends one line to `runs.jsonl` when it ends.
- **AC-003** A rerun of an interrupted `run` skips runs already in `runs.jsonl`, and `--max-cost` starts no new run once the recorded spend passes it.
- **AC-004** Plan §1 cost: a run's cost and tokens are summed over its main transcript and every subagent transcript at `bench/prices.json` rates, per model; when no transcript is found, the result JSON's cost is used and the run is marked `cost_source: result`.
- **AC-005** BENCH-05: a run is classified `finished`, `stopped` with the gate named (trust anchor, review cap, plan approval, question) or `failed` (error, timeout, nothing committed), from its result text, state file and git log.
- **AC-006** Plan §1 primary metric: a run's mutation score is killed / total mutants of its own tests after the impl swap; when the reference fails its tests, or its own suite is red, the score is `n/a` with the reason, and the report counts n/a runs per arm.
- **AC-007** Plan §1 other metrics: each run records hidden tests passed / total, whether the seeded repo's existing tests still pass, and lines changed outside the feature's request paths.
- **AC-008** Plan §1 thresholds: the report calls cost and wall time `better`, `worse` or `no call` by the median change against the previous release and `bench/thresholds.json`'s 15%, and mutation score by a seeded bootstrap 95% interval of the difference that must exclude 0; the same seed gives the same interval.
- **AC-009** Plan §1 judging: a judge packet holds one candidate and one previous diff for the same feature and run index, normalised (test files renamed, comments stripped, AC, finding and round ids and feature names removed), in a seeded random A/B order; the report gives each judge's wins, Cohen's κ and a sign-test p, and makes no judged-quality call when κ < 0.6.
- **AC-010** `report.md` holds a per-feature table of every metric by arm, each verdict, the outcome counts (finished, stopped by gate, failed) and the blob hash of the thresholds file used.
- **AC-011** Plan §1 features: `bench.py check-features` passes for the four shipped features: each has a request, a reference that passes its hidden tests, and at least 15 mutants each failing at least one hidden test; it names any mutant that passes them all.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_bench_schedule.py › test_release_tier_plans_36_interleaved_runs_same_for_same_seed | `python3 -m unittest discover -s tests -t tests -p test_bench_schedule.py -k test_release_tier_plans_36_interleaved_runs_same_for_same_seed` |
| AC-002 | tests/test_bench_runner.py › test_run_needs_yes_and_calls_claude_per_arm | `python3 -m unittest discover -s tests -t tests -p test_bench_runner.py -k test_run_needs_yes_and_calls_claude_per_arm` |
| AC-003 | tests/test_bench_runner.py › test_rerun_resumes_and_max_cost_stops_new_runs | `python3 -m unittest discover -s tests -t tests -p test_bench_runner.py -k test_rerun_resumes_and_max_cost_stops_new_runs` |
| AC-004 | tests/test_bench_transcripts.py › test_cost_sums_every_segment_with_result_fallback | `python3 -m unittest discover -s tests -t tests -p test_bench_transcripts.py -k test_cost_sums_every_segment_with_result_fallback` |
| AC-005 | tests/test_bench_outcome.py › test_classifies_finished_stopped_by_gate_and_failed | `python3 -m unittest discover -s tests -t tests -p test_bench_outcome.py -k test_classifies_finished_stopped_by_gate_and_failed` |
| AC-006 | tests/test_bench_mutation.py › test_score_kills_and_na_when_reference_fails_or_suite_red | `python3 -m unittest discover -s tests -t tests -p test_bench_mutation.py -k test_score_kills_and_na_when_reference_fails_or_suite_red` |
| AC-007 | tests/test_bench_mutation.py › test_hidden_suite_and_lines_outside_request | `python3 -m unittest discover -s tests -t tests -p test_bench_mutation.py -k test_hidden_suite_and_lines_outside_request` |
| AC-008 | tests/test_bench_stats.py › test_verdicts_by_threshold_and_seeded_bootstrap | `python3 -m unittest discover -s tests -t tests -p test_bench_stats.py -k test_verdicts_by_threshold_and_seeded_bootstrap` |
| AC-009 | tests/test_bench_judge.py › test_pairwise_packets_normalised_and_kappa_gate | `python3 -m unittest discover -s tests -t tests -p test_bench_judge.py -k test_pairwise_packets_normalised_and_kappa_gate` |
| AC-010 | tests/test_bench_report.py › test_report_has_metrics_verdicts_outcomes_and_threshold_hash | `python3 -m unittest discover -s tests -t tests -p test_bench_report.py -k test_report_has_metrics_verdicts_outcomes_and_threshold_hash` |
| AC-011 | tests/test_bench_features.py › test_shipped_features_pass_check_features (skipped without node and pnpm) | `python3 -m unittest discover -s tests -t tests -p test_bench_features.py -k test_shipped_features_pass_check_features` |

The suite's tests use a fake `claude` on `PATH`, fixture transcripts and a toy Python feature (its "tests" a `python3 -m unittest` command), so none needs node, network or money; only AC-011 needs node and pnpm.

## Must never break

- Nothing in `bench/` ships: `dist_build.py check` passes and the dist allowlist doesn't name `bench/`.
- A run writes only inside its run area: never the checkout, the user's repos or a remote (run repos have no remote, and the unattended prompt forbids pushing).
- The suite runs without node, pnpm, network or a `claude` login (AC-011's test skips without node and pnpm).
- Python 3.9 syntax and stdlib only; every file read or written as UTF-8 (`knowledge/gotchas/windows-stdout-encoding.md`).

## Failure modes

- A batch interrupted (crash, Ctrl-C, a lost session) → AC-003.
- A run that hangs → a per-run timeout ends it as `failed` → AC-005.
- A transcript missing or moved → AC-004's fallback.
- A run's tests that import its own internals → AC-006's n/a, counted.
- A mutant the request allows → AC-011.
- Too few runs to call anything → `no call` (AC-008, AC-009).
- Concurrent runs: each has its own repo copy and output files; `runs.jsonl` is appended by the parent process only.

## Out of scope

- Answering or auto-classifying past gates in unattended runs (backlog item 7, BENCH-05), beyond naming the gate.
- Running the benchmark itself (it spends real money): the first release-tier run is the user's call after merge.
- The control arm and track S measurement (backlog item 2), which use this tool.
- Changing the plugin's own behaviour.
- On Windows, killing a `claude` left running after `bench.py` itself died (console closed, Task Manager, reboot): cut at the review cap, since a pid check without the process's creation time could kill an unrelated program. The orphan finishes on its own. While it still holds the run's folder, a resume stops with a `bench:` message naming that folder (exit 2) instead of redoing the run; once the orphan has ended, the resume redoes it, and rows the orphan wrote after the redo started may add to that run's cost.
- On Windows, Ctrl-C stopping the feature's install or the setup's git calls before they end: cut at the review cap (round 4), since waiting on `procs.run` commands in slices dropped the rest of a large stdin input on POSIX. Every `procs.run` is waited on in one piece, as before; in the main thread (the install, the setup's git calls) Ctrl-C takes effect when the command ends, while judge, score and check-features calls run in workers and stop promptly. Todo: feed the input from a temporary file so the wait can be sliced safely.

## Review

**What fired:** Code (track L, a Public Surface, a large diff). Security didn't fire: risk low, no sensitive areas, and the commands it runs come from maintainer-written `feature.json`. UI didn't fire. Run without asking (L), chosen by the agent; the user decided at each review cap.

**What ran:** `sdlc:code-reviewer` on Opus, five rounds over the whole branch (`git diff 5e97366`); after B1–B5 were built in parallel workers. Reports: `.sdlc/.work/findings/2026-12-11-l-bench-07-decision-benchmark/code-reviewer-r1.md` to `-r5.md`.

| Round | Verdict | Highs and what fixed them |
|---|---|---|
| 1 | FAIL | H1 a redone run paid for earlier attempts' transcripts → cost counts only rows since the attempt started. H2 Ctrl-C didn't stop the batch → one `bench/procs.py` owns every spawn and pool, cancels and kills process groups on interrupt. H3 unreadable hidden results dropped from the totals → one hidden-test reader, counted against `hidden.count`. H4 non-ASCII output crashed on a cp1252 pipe → stdout/stderr reconfigured, tests run under `PYTHONIOENCODING=cp1252`. Mediums fixed too: failed setups cached (M1), refs not pinned to commits (M2), `pnpm.cmd` not resolved (M3), silent cost fallbacks (M4), mutants the seeded tests already killed (M5), narrow test globs (M6), runbook stopped at `run` (M7), a finished run ending in a question (M8), user plugins in the vanilla arm (M9, a warning), hmac index export (M10), one "not the work" helper (L1), offline skip (L6). |
| 2 | FAIL | R2-H1 SIGHUP or a killed parent left `claude` running → SIGHUP/SIGQUIT handled, each child's group recorded in `child.pid` and killed before a resume. Also R2-H2 (Windows Ctrl-C), R2-M1 (behavioural clone mutants: `check-features` now fails mutants with identical failing hidden tests; hidden tests narrowed in all four features), R2-L1–L4. The user granted round 3 at the cap. |
| 3 | FAIL | R3-H1 Windows `taskkill` of a stale, reused pid → **scope cut** (the user's choice): no reaping on Windows. Also R3-M1 (waits interruptible), R3-M2 (`/sdlc:` prompts as the `-p` argument; a setup without `.sdlc/` fails), R3-L2, L5, L6. |
| 4 | FAIL | R4-H1 sliced `communicate()` dropped large stdin → **scope cut** (the user's choice): `procs.run` waits in one call again. R4-H2 a folder held by a Windows orphan crashed the resume → a `bench:` error naming it, exit 2. R4-L1 fixed. |
| 5 | PASS | No high or medium. R5-L1 (the un-slicing reaches the install) handled by correcting the cut's wording here and in the README; F-b fixed. |

**Scope cuts:** see the last two `## Decisions` rows and the last two `## Out of scope` lines. No acceptance criterion was cut.

**Tickets** (in `docs/backlog.md` under BENCH-07): R4-M1/R3-M2 probe that `claude -p "/sdlc:start …"` expands the command; Windows reaping with a creation-time check; temp-file stdin so `procs.run` can be sliced, and an install timeout (R5-L1); a held folder skips its cell (R5-L2); judge pid files (R3-L4); a leaderless POSIX group's command check (R3-L1); per-mutant decisions (L5, R3-L3); scratch under the run area (L2); a lock against two runs on one `--out` (L3); a clean base after install (L4); a shorter offline probe (R2-L5). Left: F3 (an ASCII write without `encoding=` in a locked test).

**Drift and manual checks:** every changed file and module-level name has a Deviations line; no `manual` AC. `tests/test_bench_runner.py` changed twice (test-change deviations), each re-red at Base. `check-features` passed for real on the four features (node 26, pnpm 12).

**Tests:** `verify.py` passed at tree 4918aa9 (every AC red first, then green); the bench suite has 150 tests and the full suite 1295 (4 skipped) on Python 3.10.

**Lessons filed:** [child processes on interrupt](../../knowledge/gotchas/child-processes-on-interrupt.md); three lines in `.sdlc/recurring-defects.md`.

