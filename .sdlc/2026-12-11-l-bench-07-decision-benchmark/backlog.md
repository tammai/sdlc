# Backlog: 2026-12-11-l-bench-07-decision-benchmark

Record: `.sdlc/2026-12-11-l-bench-07-decision-benchmark/change.md` · Branch: `2026-12-11-l-bench-07-decision-benchmark` · Each slice gets a short `plan-B<n>.md` when it starts and ends as one commit on the branch.

| ID | Slice | FRs | ACs | Deps | Size | Status |
|---|---|---|---|---|---|---|
| B1 | Plan and run: schedule, `--yes`, repo copies and setup cache, the `claude -p` call, `runs.jsonl`, resume and `--max-cost`, transcript cost, outcome classes | — | 1, 2, 3, 4, 5 | — | M | done |
| B2 | Score: impl swap, calibration, mutation score, hidden tests, existing suite, lines outside the request | — | 6, 7 | B1 | M | done |
| B3 | Stats and report: thresholds file, verdicts, bootstrap, `report.md`, `results.json` | — | 8, 10 | B2 | S | todo |
| B4 | Judge: normalised pairwise packets, two judges, κ and sign test | — | 9 | B1 | M | todo |
| B5 | The four features (`sum`, HMAC, `shop` multi-file, `shop` bug fix) with references, mutants and hidden tests; `check-features`; runbook procedure | — | 11 | B1 | M | todo |
