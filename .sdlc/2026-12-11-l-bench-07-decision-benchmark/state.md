# 2026-12-11-l-bench-07-decision-benchmark
Status: active
Process: 3
Change: .sdlc/2026-12-11-l-bench-07-decision-benchmark/change.md   (this feature's record for people)
Track: L   (sized up because: several distinct parts: runner, scoring, stats, judging, four fixture features; footprint: 40 files)
Risk: low
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-12-11
Base: 5e97366
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: fb08399 tree 6ebb69d366bf33b1b4cb025c400bc7ca90ad242c
Slice: B3   Slice base: fb08399   Slice gates: none
Current: Stage 2 – Build

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [ ] 2 Build
- [ ] 3 Review   — the change file's ## Review
- [ ] 4 Ship     — PR: (Learn: knowledge, recurring-defects.md)

## How the build runs
parts in fresh sessions (backlog.md), each part inline

## Handoff
- old harness to port from: docs/audits/2026-12-11-cost-quality-benchmark/bin/{run.sh,collect.py} and costrev/phase.py (transcript parsing, price table, per-phase split); keep that folder untouched
- claude -p --output-format json gives session_id, total_cost_usd, modelUsage, result, subtype, is_error; transcripts live under ~/.claude/projects/<cwd with / and . as ->/<session_id>.jsonl, subagents in <session_id>/subagents/*.jsonl (check the real layout on this machine before coding)
- dist: .github/dist-allowlist.txt is an allowlist, so bench/ is excluded by not listing it; tests/test_dist_build.py and dist_build.py check must still pass
- audit's hidden tests to carry over: docs/audits/2026-12-11-cost-quality-benchmark/hidden/{sum,hmac-crypto}.hidden.test.ts
- setup none in this repo (the plugin's own): verify runs the AC tests; run the full suite by hand with python3.10 tests/run_parallel.py
- after B1: `bench` is a package (tests import `from bench import x` after `import bench_helpers`, which puts the repo root on sys.path); `bench/bench.py` swaps its own folder for the repo root on sys.path. A run record in `runs.jsonl` holds `id feature arm ref round repo base outcome outcome_detail cost cost_source by_model …`; B2 scores each record's `repo` against its `base`. `tests/bench_helpers.py` has `BenchCase` (toy features, fake claude, plugin repo tagged v1/v2). verify counts every module-level name in bench/ as surface: add new ones to the "bench internals" deviation line's list (a new deviation per part).

## Tasks
1. **B1 schedule, runner, transcripts, outcome** — AC-001 AC-002 AC-003 AC-004 AC-005
   - Files: `bench/bench.py`, `bench/schedule.py`, `bench/runner.py`, `bench/transcripts.py`, `bench/outcome.py`, `bench/prices.json`, `bench/README.md`, `tests/test_bench_schedule.py`, `tests/test_bench_runner.py`, `tests/test_bench_transcripts.py`, `tests/test_bench_outcome.py`, `tests/bench_fixtures/`
2. **B2 mutation and metrics** — AC-006 AC-007
   - Files: `bench/mutation.py`, `bench/metrics.py`, `bench/bench.py`, `tests/test_bench_mutation.py`, `tests/bench_fixtures/`
3. **B3 stats and report** — AC-008 AC-010
   - Files: `bench/stats.py`, `bench/report.py`, `bench/thresholds.json`, `bench/bench.py`, `tests/test_bench_stats.py`, `tests/test_bench_report.py`
4. **B4 judging** — AC-009
   - Files: `bench/judge.py`, `bench/bench.py`, `tests/test_bench_judge.py`
5. **B5 features, check-features, runbook** — AC-011
   - Files: `bench/features/`, `bench/bench.py`, `tests/test_bench_features.py`, `docs/runbook.md`, `CONTRIBUTING.md`, `docs/backlog.md`, `CHANGELOG.md`

## Public Surface
- command `bench.py plan|run|score|judge|report|check-features` — AC-001

## Test lock
- `tests/test_bench_judge.py` sha256:6c5306e694de1cc15d09d94842c8ac935a40bc0077deb0e9439e1936cb67a9a4
- `tests/test_bench_mutation.py` sha256:f104852abc8de9b1ffd70bef876126559447d0e8f0efcd1263ad32aaef0765fe
- `tests/test_bench_outcome.py` sha256:5ec50d818d45b342e8b89c7c974656dfe7da011f8437f785646a1f7d25846a2d
- `tests/test_bench_report.py` sha256:896b859e96bd6b3f834eb2a3ea61066ca600f98d73e16c1cfcdc265066454dda
- `tests/test_bench_runner.py` sha256:bf46834a87630d5aad2b41dc916ca2d9d68501d0fdc9ab404de94cba5e7d2349
- `tests/test_bench_schedule.py` sha256:ecf2fae2c5722345e9ae32324dee35e0062f0c6b853f566c9177da9be131c9e0
- `tests/test_bench_stats.py` sha256:73bde239112c7d3e8c8307a1c4005b7d17380177f2c5ae92268686bc2f628146
- `tests/test_bench_transcripts.py` sha256:17a5ee4bf6766a4c2ed9376cac23345bdb3f2b8004015ce8b522cbac5723bb57

## Gate log
- 2026-12-11 Stage 1: pass — plan approved by the user (L; asked: judge models and feature set)
- 2026-12-11 B2, B4, B5 run in parallel Orca workers at the user's request (worktrees off this branch); B4 and B5 now depend on B1 only (B5 shares B2's feature.json contract, fixed in the worker specs; B3 still waits for B2). Workers don't call state.py: the coordinator merges, records red at Base and verifies.

## Deviations
- 2026-12-11 setup What: sdlc setup none (the plugin's own repo). Why: as in earlier features. Effect: verify runs the AC tests; the suite by hand on Python 3.10.
- 2026-12-11 test-change tests/test_bench_runner.py What: the resume test now plants a half-made run folder and checks it is redone; two tests added (a hung run is a timeout, a missing ref is named). Why: the resume comment claimed what the test didn't check. Effect: stronger checks; re-red at Base.
- 2026-12-11 tests/bench_helpers.py What: shared fixtures for the bench tests (toy features, fake claude, a plugin repo with two tags). Why: four test files use them. Effect: test-only.
- 2026-12-11 bench/__init__.py bench/features.py What: the package marker and the feature loader, files the plan's task list left out. Why: bench/ is a package so its modules don't collide with test modules; features load in one place. Effect: none outside bench/.
- 2026-12-11 bench internals What: module-level names in bench/ (FeatureError RunError Runner active_state append_jsonl arm_kind build_plan call_claude changed classify cmd_plan cmd_run common default_root export_plugin git load load_one load_prices main price_for project_dir read_jsonl run_cost safe say tree_hash). Why: helpers of the maintainer tool, imported only by bench/ and its tests; the tool's surface is the bench.py command. Effect: no public surface; bench/ never ships.
- 2026-12-11 B2 built by an Orca worker What: B2 ran in a parallel worktree (bench-b2-score) and was merged; its red step was recorded at Base with verify.py red --at. Why: the user asked to run the independent parts in parallel. Effect: same tests, red at Base, then green.
- 2026-12-11 bench/mutation.py What: mutation record adds timed_out names; test commands run with PYTHONDONTWRITEBYTECODE=1; install runs in a scratch copy only when it has no node_modules. Why: a hung mutant is listed as killed; a same-size mutant swapped within a second reused stale bytecode. Effect: one extra key in scores.jsonl; none for node features.
- 2026-12-11 bench/globs.py bench/metrics.py What: the glob walk skips .git and node_modules; the no-tests check precedes the own-suite check; lockfiles, .sdlc/, .claude/ and CLAUDE.md left out of line counts; lines_outside_request null without request_paths; an unreadable vitest report is total null; a run that can't be scored is named, not recorded, and score exits 2. Why: cases the spec left open. Effect: as described in bench/README.md.
- 2026-12-11 bench internals B2 What: module-level names CONTRACT LOCKFILES NOT_THE_WORK counted diff_rows existing_green hidden_tests lines parse_numstat score_all score_run summary _git INSTALL_OUTPUT ScoreError copy_repo impl_swap mutant_names mutation_score na overlay run_cmd SKIP_DIRS compile_glob files match cmd_score. Why: helpers of the maintainer tool; its surface is the bench.py command. Effect: no public surface; bench/ never ships.
- 2026-12-11 B4 built by an Orca worker What: B4 ran in a parallel worktree (bench-b4-judge) and was merged (bench.py and README conflicts with B2 kept both sides); red recorded with bench/judge.py set aside. Why: the user asked to run the independent parts in parallel. Effect: same test, red then green.
- 2026-12-11 bench/judge.py What: the prompt goes to claude on stdin; test files recognised by name or folder, not feature.json's tests globs; the request read from feature.json and each packet saved to judge/packets/; skipped pairs and unreadable replies recorded in judgments.jsonl (an unreadable one asked again); kappa 1.0 when both judges gave one same answer throughout. Why: argv size limits, B2's globs weren't merged yet, judges need the request, summarise counts skips from judgments alone. Effect: stdin to the real CLI not yet tried.
- 2026-12-11 bench/bench.py judge What: judge also takes --jobs and --timeout. Why: parallel judge calls, a hung call given up. Effect: CLI only.
- 2026-12-11 bench internals B4 What: module-level names ALPHA HASH_COMMENTS IMPORT_LINE JudgeError KAPPA_MIN PROMPT SCRUB SKIP_DIRS SKIP_NAMES SLASH_COMMENTS TEST_DIRS TEST_NAME ab_order ask changed_files is_test judge_area normalise packet pairs parse_verdict scrub strip_comments summarise add_judge cmd_judge. Why: helpers of the maintainer tool; its surface is the bench.py command. Effect: no public surface; bench/ never ships.
- 2026-12-11 B3 built by an Orca worker What: B3 ran in a parallel worktree (bench-b3-report) and was merged; red recorded with bench/stats.py and bench/report.py set aside. Why: the user asked to run the independent parts in parallel. Effect: same tests, red then green.
- 2026-12-11 bench/report.py bench/stats.py What: the judged-quality call keeps judge.summarise's direction only when kappa >= kappa_min and p < sign_test_alpha from thresholds.json; the median change is rounded to 9 decimals before the threshold compare and a previous median of 0 gives no call; cost and wall count every run whatever its outcome, a run with no cost left out of cost figures, lines outside the request shown as a mean; a missing run area or broken thresholds file is a bench: message, exit 2. Why: judge.py untouched, exactly 15% must be a call in floating point, cases the spec left open. Effect: as bench/README.md says.
- 2026-12-11 bench internals B3 What: module-level names MIN_RUNS median_verdict bootstrap_interval mean_verdict mutation_scores compare _values HERE ROOT THRESHOLDS PRICES ARM_ORDER INPUTS THRESHOLD_KEYS ReportError blob_hash load_thresholds prices_as_of outcomes arm_metrics judging build render write _latest _median _mean _num _counts _verdict_line cmd_report add_report. Why: helpers of the maintainer tool; its surface is the bench.py command. Effect: no public surface; bench/ never ships.

## Open questions
-
