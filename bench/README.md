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

## Judging (full tier)

```sh
python3 bench/bench.py judge --out ~/bench/3.30 --yes --seed 1        # --judges opus,sonnet by default
```

- **Pairs:** each `candidate` run against the `previous` run of the same feature and round, one pair at a time; a pair whose either side isn't `finished` is skipped and counted. Vanilla runs are not judged.
- **Blinding:** both diffs (base to work tree, committed or not, without `.sdlc/`, `.claude/`, `CLAUDE.md` and lockfiles) are normalised: test files renamed `test_1.<ext>`… in sorted order (imports updated), comments stripped, AC, finding and round ids, dated feature slugs and the words sdlc, vanilla, candidate and previous removed. The A/B order is drawn per pair from `--seed` and recorded. Each packet is kept in `judge/packets/<pair>.txt` to check by eye.
- **Judges:** each model answers one forced choice per packet through `claude -p` (no plugin, the prompt on stdin), as JSON `{"winner": "A"|"B", "reason": …}`. One line per pair and judge goes to `judgments.jsonl`, with the order and the winning arm; rerunning skips what's recorded and asks again where the reply was unreadable. Without `--yes` it prints the number of calls and starts none.
- **Call:** each judge's wins, Cohen's κ between the two judges, and an exact two-sided sign test on the pairs they agree on. `candidate better` or `previous better` only when κ ≥ 0.6 and p < 0.05; otherwise `no call`.

## Files

| Path | What |
|---|---|
| `bench.py` | the command |
| `features.py`, `features/<name>/feature.json` | the features: the request, the seeded repo, the estimate |
| `schedule.py` | arms, tiers, rounds |
| `runner.py` | plugin export, set-up bases, the `claude -p` call, `runs.jsonl` |
| `transcripts.py`, `prices.json` | cost from the transcripts |
| `outcome.py` | finished, stopped or failed |
| `judge.py` | normalised pairwise packets, the judge calls, κ and the sign test |
