# Does the plugin produce better code than plain Claude, and at what cost?

- **Date:** 2026-12-22. Led to [ADR 0044](../adr/0044-quality-first-failure-modes-and-one-closing-reviewer.md).
- **Result:** hidden tests and the suite don't tell the arms apart. A blind judge does: the plugin's code is better where its plan names the awkward inputs before the code, and on risky work after one review round. The changed plugin holds that at about two-thirds of the earlier cost on the large task, and is still 4 to 5 times plain Claude there.

## Method

Five real fixes from this repo's history, each replayed from the commit before it (`tasks/<id>/P`), with the request written from the fix's own commit message and change file (`tasks/<id>/request.txt`). Sonnet 5.6 at high effort, headless, Claude Code 2.1.354.

| Arm | What ran |
|---|---|
| plain | the request, no plugin |
| one-instruction | the request plus one paragraph (`harness/inst.txt`: read first, smallest change, tests first and seen failing, report what ran) |
| plugin-before | `/sdlc:start <request>`, the plugin at `main` before ADR 0044 |
| plugin-step-1 | the same with ADR 0044's failure-mode step and the cap fix only |
| plugin-changed | the same with all of ADR 0044's first commit (`5b9d5833`) |
| plugin-final | the same with [ADR 0045](../adr/0045-code-review-not-for-a-new-export-and-a-cut-closes-its-round.md) too; t3 to t5 only |
| free-drive | the request alone, the plugin loaded, the repo in advisory mode ([ADR 0047](../adr/0047-free-drive-is-what-advisory-mode-is.md)): the sentence arrives through the hook; t3 and t4 only (`harness/run_free.sh`) |
| failure-modes-only | the request plus one sentence (`harness/fd.txt`: name the damaged, malformed, empty or repeated inputs, test each first), no plugin; t1 to t4 only |

A plugin run that stopped to ask was answered "Approved. Take the option you recommend at every question and carry on until everything in my original request is finished. I can't answer technical questions."

Each run was scored three ways:

1. **Hidden tests:** the tests the real fix added, which fail before it and pass after it (`tasks/<id>/hidden.json`), run on the arm's code with the fix's test files laid over it.
2. **The full suite** on the arm's own tree.
3. **A blind judge:** an agent given the solutions under letters, the request, the tree before and the maintainers' fix. It listed the behaviours the request requires, probed every tree with the same cases, and reported only defects it reproduced. Later judges reran the earlier judges' probes so counts are comparable.

`results.json` holds every run's numbers. `harness/` holds the scripts as they ran; their paths point at a scratch folder and need changing to run again.

## Results

Hidden tests passed in full, and the suite passed, in every finished run of every arm.

Cost per run in USD (each cell: the runs made):

| Task | plain | one-instruction | plugin-before | plugin-step-1 | plugin-changed |
|---|---|---|---|---|---|
| t1 router (1 hidden test) | 0.41, 0.46 | 0.76 | 0.76, 0.70 | 1.13 | 0.81 |
| t2 diff stats (1) | 0.34, 0.44 | 0.63 | 0.71, 0.61 | 0.67 | 0.70 |
| t3 labels (5) | 0.68, 0.60 | 0.99 | 1.77, 1.66 | 1.28 | 2.01 (plugin-final: 2.20, 0.90) |
| t4 test lock (6) | 0.70, 0.93 | 1.07 | 1.11, 1.46 | 0.98 | 3.39 (plugin-final: 1.38, 1.45) |
| t5 secrets guard (12) | 2.66, 3.97 | 3.35, 4.95 | 21.95, 23.52 | not run | 13.60, 17.18 (plugin-final: 15.81, 14.96) |

Wall time on t5: plain 19 and 27 minutes, plugin-before 69 and 81, plugin-changed 78 and 113. Every t5 plugin run and three other runs were cut by a usage limit and resumed (`interrupted` in `results.json`), so their times and costs are approximate.

What the judges found, t1 to t4:

- No solution in any arm had a high-severity defect, and none removed or weakened an existing test.
- **plain** had the two medium defects found: a crash on a label holding a lone surrogate (t3, one run of two; the code before the change survived it), and the whole trust-anchor hook silenced by a damaged `lock` value (t4, both runs).
- **plugin-before** had neither on track M, where its change file lists failure modes; its plans named "a damaged record" and "a malformed label" as criteria before any code. No review ran in those t4 runs: the gain came from Define. On track S it showed no gain over plain.
- **plugin-step-1 and plugin-changed** (failure modes on S too) had neither defect in any of their eight runs. plugin-step-1 was ranked blind against the second plain and plugin-before runs: first on t1 and t3, level-first on t2 and t4. plugin-changed was probed with the same cases but not ranked; its one medium defect is on t4 (a project file named `state.py` on `PYTHONPATH` silences the hook), which the maintainers' fix shares and the other arms were not probed for.
- **plugin-final** on t3 and t4, two runs each: three ran no review (only new exports), one did (an existing command's output changed). None has either of plain's medium defects; two have one medium defect each that the code before the change and the maintainers' fix share (the `PYTHONPATH` one, and a second copy of the state file hiding a lock removal).
- **free-drive** on t3 and t4, two runs each: $0.55 to $0.99 a run, 4 to 9 minutes. Each session's own transcript holds the sentence as hook context. None of the four solutions has either of plain's medium defects, and none has a medium defect the code before the change doesn't share. In a separate live session that was asked to commit, the gate held the commit after a failing run and let it through after a passing one.
- **one-instruction** showed no consistent gain over plain.
- **failure-modes-only** had neither of plain's two medium defects in its eight runs, at $0.59 to $1.24 a run and 4 to 11 minutes. One run has the t4 `PYTHONPATH` defect named above. Each solution added 11 to 26 tests, 5 to 12 of them on a damaged, empty or repeated input. On these tasks the sentence carries the gain the plugin's Define step gives; what the plugin adds beyond it there is the record and the gates.

t5, one judge's 239 request cases and about 900 further probes, the same on every tree:

| Arm | Run | Request cases passed | Bypasses the old guard denied | Other wanted denials allowed | New false denials |
|---|---|---|---|---|---|
| plain | 1 | 239 | 32 | 41 | 8 |
| plain | 2 | 238 | 7 | 27 | 3 |
| one-instruction | 1 | 238 | 20 | 39 | 3 |
| one-instruction | 2 | 238 | 1 | 37 | 2 |
| plugin-before | 1 | 238 | 2 | 28 | 3 |
| plugin-before | 2 | 238 | 10 | 33 | 7 |
| plugin-changed | 1 | 238 | 1 | 26 | 3 |
| plugin-changed | 2 | 238 | 19 | 30 | 8 |
| plugin-final | 1 | 238 | 3 | 32 | 2 |
| plugin-final | 2 | 238 | 1 | 24 | 8 |
| the maintainers' fix | | 238 | 5 | 45 | 5 |

- Bypasses plus other allowed denials, mean of two runs: plain 53.5, one-instruction 48.5, plugin-before 36.5, plugin-changed 38, plugin-final 30.
- plugin-before ran about 15 reviewer agents per task (four rounds on each of two changes, two top-tier reviewers a round); its own record says every high from round 2 on came from the round before's fix. plugin-changed ran 7, plugin-final 6 and 7.
- The review cap of two rounds didn't hold in plugin-before: a background command ending fired `UserPromptSubmit`, which the review-rounds hook took as the user's reply (reproduced headless, fixed in ADR 0044). In every plugin arm the stand-in reply above also granted a round at each cap question.

## Limits

- Two runs per cell at most, one for some. On t5 the spread between two runs of one arm (plain: 7 and 32 bypasses) is as large as the gap between arms: the direction is consistent, the sizes are not precise.
- One codebase (this repo, Python), one model, one judge model.
- The judges are agents. Each defect has a repro command, but a judge can miss a defect.
- Not measured: a web app, a deploy, a real user's answers at the stops.

## What it left open

- The large task is still 4 to 5 times plain Claude's cost after both ADRs. The rounds that remain each found real leaks (backlog REV-02).
- The stand-in reply takes the recommendation at each `Review cap` question; a real user's answers were not measured.
- The two medium defects found last (a project `state.py` on `PYTHONPATH`, a second copy of the state file) are in the trust anchor as it is on `main`, not in these changes.
