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

## Files

| Path | What |
|---|---|
| `bench.py` | the command |
| `features.py`, `features/<name>/feature.json` | the features: the request, the seeded repo, the estimate |
| `schedule.py` | arms, tiers, rounds |
| `runner.py` | plugin export, set-up bases, the `claude -p` call, `runs.jsonl` |
| `transcripts.py`, `prices.json` | cost from the transcripts |
| `outcome.py` | finished, stopped or failed |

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
