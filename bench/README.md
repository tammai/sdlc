# sdlc benchmark

Measures what a release costs and whether it got better: the previous release, a candidate and plain Claude Code (vanilla) on the same fixed features, run headless with `claude -p`. Built for BENCH-07 of the [2026-12-11 cost and quality audit](../docs/audits/2026-12-11-cost-quality-benchmark.md); a maintainer tool, never shipped (`.github/dist-allowlist.txt` leaves `bench/` out). Python 3.9+, standard library only. Real runs need `claude` logged in, and node with pnpm for the TypeScript feature repos.

## Run it

```sh
python3 bench/bench.py plan --previous sdlc--v3.29.1 --candidate HEAD                 # the schedule and estimate
python3 bench/bench.py run  --previous sdlc--v3.29.1 --candidate HEAD --out ~/bench/3.30 --yes --max-cost 25
```

- **Tiers:** `--tier release` (default) runs each feature × arm 3 times with objective metrics only (about $15); `--tier full` runs 5 and adds judging (about $60). `--runs` overrides the count.
- **Order:** each round holds every feature × arm once, shuffled by `--seed`, so drift over the hours hits every arm alike.
- **Money:** `run` prints the estimate and starts nothing without `--yes`. `--max-cost` starts no new run once that many USD are spent (runs already going finish). `--jobs` (default 2) runs that many at once.
- **Resume:** each finished run is one line in `runs.jsonl`; run the same command again and it skips those. A run folder without a line (an interrupted run) is started again from a fresh copy.
- **Setup:** the sdlc arms start from the feature repo set up once per plugin version by a headless `/sdlc:setup`, cached in `bases/` (its cost is in `setups.jsonl`, apart from the runs').

## What a run records

One line in `runs.jsonl`: the cell (`feature`, `arm`, `ref`, `round`), the repo and its base commit, wall time, and:

- **Cost and tokens** summed over every transcript segment Claude Code wrote for the run (the main session, its subagents, any other session started in the run's folder), at the rates in `prices.json`; `cost_source: result` when no transcript was found and the result's `total_cost_usd` stands in. A model `prices.json` doesn't know is listed in `unpriced_models`.
- **Outcome:** `finished`; `stopped` waiting for a person, with the gate (`trust_anchor`, `review_cap`, `plan_approval`, `question`, or `unfinished` when an sdlc state file is still active); or `failed` (`timeout`, `no result`, `error`, `nothing changed`).

## Score the runs

```sh
python3 bench/bench.py score --out ~/bench/3.30 [--jobs 2] [--timeout 600]
```

Each run in `runs.jsonl` not yet in `scores.jsonl` gets one line there (resumable like `run`; appended by the parent process only). Every step works in a scratch copy of the run's repo, never in the repo itself. It reads these `feature.json` keys: `impl`, `tests`, `test_command`, `reference`, `mutants` (required), `install`, `hidden`, `existing_tests`, `request_paths` (optional). Globs: `**` crosses folders, `*` and `?` don't; `.git` and `node_modules` are never walked.

- **Mutation score** (`mutation: {score, killed, total, survived, timed_out, na_reason}`): delete the files matching `impl` and not `tests`, copy `reference/` over the repo, then each `mutants/<nn-name>/` (its `WHY.md` stays out); a mutant is killed when `test_command` exits non-zero, or hangs past `--timeout` (listed in `timed_out`). `n/a`, with the reason, when the run added or changed no file matching `tests` (`no tests`), when its own suite is red as it left it (`own suite red`), or when the reference fails that suite (`tests coupled to the run's own code`).
- **Hidden tests** (`hidden: {passed, total}`): `hidden.files` copied in, `hidden.command` run with `{report}` set to an absolute path; `report: vitest` reads `numPassedTests` and `numTotalTests`, `report: exit` gives 1/1 on exit 0, else 0/1.
- **Existing tests** (`existing_green`): the files matching `existing_tests.globs` restored from the run's base commit, then `existing_tests.command`; `null` when the feature has none.
- **Lines** (`lines_changed`, `lines_outside_request`): added plus removed lines from base to the run's tree, committed or not, leaving out `.sdlc/`, `.claude/`, `CLAUDE.md` and lockfiles; outside the request = in files no `request_paths` glob matches.
- `install` runs once in each scratch copy that has no `node_modules`. Test commands run with `PYTHONDONTWRITEBYTECODE=1`.

## Judging (full tier)

```sh
python3 bench/bench.py judge --out ~/bench/3.30 --yes --seed 1        # --judges opus,sonnet by default
```

- **Pairs:** each `candidate` run against the `previous` run of the same feature and round, one pair at a time; a pair whose either side isn't `finished` is skipped and counted. Vanilla runs are not judged.
- **Blinding:** both diffs (base to work tree, committed or not, without `.sdlc/`, `.claude/`, `CLAUDE.md` and lockfiles) are normalised: test files renamed `test_1.<ext>`… in sorted order (imports updated), comments stripped, AC, finding and round ids, dated feature slugs and the words sdlc, vanilla, candidate and previous removed. The A/B order is drawn per pair from `--seed` and recorded. Each packet is kept in `judge/packets/<pair>.txt` to check by eye.
- **Judges:** each model answers one forced choice per packet through `claude -p` (no plugin, the prompt on stdin), as JSON `{"winner": "A"|"B", "reason": …}`. One line per pair and judge goes to `judgments.jsonl`, with the order and the winning arm; rerunning skips what's recorded and asks again where the reply was unreadable. Without `--yes` it prints the number of calls and starts none.
- **Call:** each judge's wins, Cohen's κ between the two judges, and an exact two-sided sign test on the pairs they agree on. `candidate better` or `previous better` only when κ ≥ 0.6 and p < 0.05; otherwise `no call`.

## Report

```sh
python3 bench/bench.py report --out ~/bench/3.30 [--seed 0]
```

Writes `report.md` and `results.json` (every number the report shows) into the run area, from `plan.json`, `runs.jsonl`, `scores.jsonl` and `judgments.jsonl`; a missing one is named in the report, not an error. The rules are in `thresholds.json`, set before any data; the report names it with its git blob hash (`git hash-object bench/thresholds.json`), and the `as_of` of `prices.json`.

- **Table:** per feature, one row per arm (vanilla too, as a reference): runs, cost median and mean, wall median, mutation score mean and n/a count, hidden tests passed/total, existing tests green, mean lines outside the request, and the outcomes (finished; stopped, by gate; failed, by reason). Cost and wall time count every run, whatever its outcome.
- **Cost and wall time:** the candidate's median against the previous release's: `better` when lower by at least `cost_median_change` / `wall_median_change` (15%; exactly 15% is a call), `worse` when higher by at least it, else `no call`.
- **Mutation score:** the difference of means (candidate − previous, `n/a` runs left out and counted) with a percentile bootstrap interval (`bootstrap.resamples`, `bootstrap.confidence`, each side resampled with replacement, `random.Random(--seed)`): `better` or `worse` only when the interval excludes 0. The same seed gives the same interval.
- Fewer than 2 values on either side: `no call`.
- **Judged quality** (when `judgments.jsonl` exists): the judging summary, `no call` unless κ ≥ `kappa_min` and the sign test's p < `sign_test_alpha`.

## Files

| Path | What |
|---|---|
| `bench.py` | the command |
| `features.py`, `features/<name>/feature.json` | the features: the request, the seeded repo, the estimate |
| `schedule.py` | arms, tiers, rounds |
| `runner.py` | plugin export, set-up bases, the `claude -p` call, `runs.jsonl` |
| `transcripts.py`, `prices.json` | cost from the transcripts |
| `outcome.py` | finished, stopped or failed |
| `metrics.py`, `mutation.py`, `globs.py` | `score`: mutation score, hidden and existing tests, lines changed; the feature globs |
| `judge.py` | normalised pairwise packets, the judge calls, κ and the sign test |
| `stats.py`, `report.py`, `thresholds.json` | `report`: the verdicts, `report.md` and `results.json` |
| `check_features.py`, `features/` | the four features, their seeded repos, and `check-features` |

## The features and check-features

| Feature | Repo | Request |
|---|---|---|
| `sum` | `_repos/lib` (the audit's tiny library: `add`) | S-sized: `sum(values)`, a `RangeError` on non-finite input |
| `hmac` | `_repos/lib` | high risk: `verifySignature(payload, signature, secret)`, HMAC-SHA256 hex, constant-time compare, false on malformed input |
| `shop-discount` | `_repos/shop` (cart, catalog, tax, receipt, all in integer cents, with tests) | multi-file: percentage and fixed discounts before tax, on the result and the receipt |
| `shop-rounding` | `_repos/shop` | a bug fix from "Some customers say their order total is a cent off.": the seeded `parsePrice` floors `parseFloat(text) * 100` |

Each `features/<name>/` holds `feature.json` (the contract below), `reference/` (the right implementation: every non-test file the `impl` globs match, in full), `mutants/<nn-name>/` (at least 15, each the reference with one plausible defect: only the files it changes, in full, and a one-line `WHY.md`) and `hidden/` (the acceptance tests, copied into the repo when judged). `_repos/` holds the seeded repos the features share; it has no `feature.json`, so it is not a feature. The `sum` and `hmac` hidden tests are the audit's, unchanged.

- **feature.json:** `request`, `repo`, `estimate_usd`; `install` (argv, run in a fresh repo copy: `pnpm install --frozen-lockfile`); `impl` and `tests` (globs: `**` crosses folders, `*` doesn't); `test_command`; `reference`, `mutants`; `hidden` (`files` as destination → source, `command` with `{report}` for the reporter's JSON, `report`: `vitest` or `exit`); `existing_tests` (`globs`, `command`); `request_paths`.
- **Impl swap:** in a scratch copy, delete every file matching `impl` and not `tests`, copy `reference/` over the repo root, then a mutant's files over that.
- **Seeded repos** pin their versions in `package.json` and `pnpm-lock.yaml`, git-ignore `node_modules`, and leave esbuild's build script off in `pnpm-workspace.yaml` (pnpm 11+ fails an install that leaves a build script undecided). The first install on a machine needs the network to fill the pnpm store. `bench.py run` installs each base repo once, after its first commit and before `/sdlc:setup`, so every run starts installed.

```sh
python3 bench/bench.py check-features                       # all four; about a minute on a warm pnpm store
python3 bench/bench.py check-features --features sum,hmac
```

For each feature, in a scratch copy of its repo: install; the seeded repo must fail the hidden tests; the reference must pass all of them and the repo's existing tests; then each mutant must fail at least one hidden test. It prints one line per feature, names every mutant that passes them all, and exits 1 when any check fails (2 for a malformed feature). A mutant that survives is either allowed by the request (drop it: killing it would reward tests stricter than the request) or shows a gap in the hidden tests (add the case, if the request states it). Run it after changing a feature, a seeded repo or its pinned versions. `tests/test_bench_features.py` runs it on the shipped features when node and pnpm are on `PATH`, and skips otherwise.
