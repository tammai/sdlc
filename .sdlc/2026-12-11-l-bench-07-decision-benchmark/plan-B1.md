# Part plan: 2026-12-11-l-bench-07-decision-benchmark B1

**Record:** `.sdlc/2026-12-11-l-bench-07-decision-benchmark/change.md` · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **Package and features loader** — AC-001
   - Files: `bench/__init__.py`, `bench/features.py`, `bench/bench.py`, `bench/README.md`
   - Test first: `tests/test_bench_schedule.py`
   - Then: `bench/` is a package; `bench/bench.py` puts the repo root first on `sys.path` (its own folder would shadow the package) and dispatches subcommands. A feature is `bench/features/<name>/feature.json` (`request`, `repo`, `estimate_usd: {vanilla, sdlc}`); `--features-dir` points elsewhere (tests).
2. **Schedule** — AC-001
   - Files: `bench/schedule.py`
   - Then: arms `previous`, `candidate`, `vanilla`; tiers `release` (3 runs, no judging) and `full` (5, judging); round r holds every feature × arm once, shuffled by `random.Random(seed * 1000 + r)`; estimate = Σ the feature's `estimate_usd` for the arm kind. `plan --json` prints it.
3. **Runner** — AC-002, AC-003
   - Files: `bench/runner.py`, `tests/test_bench_runner.py`
   - Then: `run` refuses without `--yes` (exit 2, prints the estimate). Exports each ref with `git archive` from `--plugin-repo` (default the checkout) into `<out>/plugins/<ref>/`; builds one base repo per (arm kind, version, feature repo): a copy, `git init` and a commit under a fixed bench identity, and for sdlc arms one unattended `/sdlc:setup` run (recorded in `setups.jsonl`, cost apart), then a commit of what it left. Each run: a copy of its base in `<out>/runs/<id>/repo`, `claude -p` (from `--claude`; a `.py` path runs under this Python) with `--plugin-dir` for sdlc arms, its stdout in `result.json`, a timeout; one line appended to `runs.jsonl` by the parent only. A rerun skips recorded ids and clears a half-made run folder; `--max-cost` starts no run once recorded spend (runs and setups) passes it; `--jobs` threads.
4. **Transcript cost** — AC-004
   - Files: `bench/transcripts.py`, `bench/prices.json`, `tests/test_bench_transcripts.py`
   - Then: the project folder is the run repo's real path with each non-alphanumeric character as `-`, under `$CLAUDE_CONFIG_DIR/projects` (else `~/.claude/projects`); every `*.jsonl` under it is one of the run's segments (main, subagents, other sessions in that folder); else the folder holding `<session_id>.jsonl`. Assistant messages deduped by message id (last usage wins); cost per model from `prices.json` (exact id, else family); no transcript → the result's `total_cost_usd`, `cost_source: result`.
5. **Outcome** — AC-005
   - Files: `bench/outcome.py`, `tests/test_bench_outcome.py`
   - Then: `failed` for a timeout, unreadable result or an error result; `stopped` with the gate (`trust_anchor`, `review_cap`, `plan_approval`, `question`, or `unfinished` when an sdlc state file is still active) from the result text and state files; `finished` when the repo changed since its base (a commit or a dirty tree outside `.sdlc/`); else `failed: nothing changed`.

## Public Surface

- command `bench.py plan|run` — AC-001
