# Benchmark artifacts (2026-12-11)

The scripts and data behind [the audit](../2026-12-11-cost-quality-benchmark.md), kept as they ran. They are a one-off harness, not plugin code: paths are hard-coded to the scratchpad folder the runs used (`S=` at the top of each script), so set that before reusing any of them. Plan step 1 replaces them with a maintained harness.

| Path | What it is |
|---|---|
| `bin/run.sh` | One headless `claude -p` run: `run.sh <version|vanilla> <repo> <label> <prompt>` |
| `bin/batch.sh` | Runs a batch file (`label|version|prompt|source repo`) one run after another |
| `bin/collect.py` | Per-run metrics and hidden-test results into `results.json`, with per-arm statistics and exact permutation tests |
| `bin/mkblind.py`, `bin/mkjudge.py` | Blind packets and judge prompts for the review reports |
| `bin/mkcode.py`, `bin/mkcodejudge.py` | Blind packets and judge prompts for the code |
| `bin/mkspecs.py` | Worker prompts for the repeat runs |
| `hidden/` | Hidden acceptance tests, copied into a run's `src/` and run with vitest |
| `results.json` | Per-run metrics for the 3.29.1 arms |
| `blind/` | The packets the judges read and their verdicts |
| `blind-key/` | Which label is which run |
| `costrev/` | Per-phase cost from the session transcripts (`phase.py`, `an.py`, `agg.py`) |

Not kept: the run repos, the raw run output and the transcripts.
