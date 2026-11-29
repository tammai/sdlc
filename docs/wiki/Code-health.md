# Code health

Every review sdlc runs looks at one change's diff. In a codebase that agents maintain for months, what builds up across many changes is never looked at as a whole: the same logic added again in another folder, tests that pile up, CI that grows a job per feature, code nothing calls any more, rules and docs edited a line at a time. `/sdlc:code-health` is that periodic whole-codebase review. It's read-only, it works without `/sdlc:setup`, and it works outside git.

```
/sdlc:code-health              # the whole repo
/sdlc:code-health src/ api/    # only these paths
```

It is not [`/sdlc:doctor`](Health-check.md), which checks the machine, the plugin and the setup. Code health runs doctor too and puts its problems in the same report.

## What it looks for

| Lane | Areas |
|---|---|
| code | **Duplicated logic** · **Slow data access** (N+1, a query or fetch in a loop, the same expensive work on every call) · **Dead code** (files, exports, flags and config nothing uses) |
| tests | **Duplicated tests** · **Tests run more than needed** (the suite twice in a pipeline, setup repeated per test, sleeps) |
| ci | **CI waste** (no cache, serial jobs, no path filters, a wide matrix, the same install in several jobs), read together with the build files CI calls (`package.json`, `Makefile`, `tox.ini`, …) |
| knowledge | **Leftovers of a replaced rule** (two places stating one rule differently) · **Stale knowledge** (CLAUDE.md, rules, `knowledge/`, README, docs and sdlc's own records naming what's gone, or describing behaviour that changed) |

Not covered: bugs (bug-hunter's `/hunt`), security and personal data (`/audit`), style (linters), anything only a measurement could show. It reads the code and reasons about it; it doesn't run the app, count queries or fetch CI timings.

## How a run goes

1. **Facts and cost.** `scripts/code_health.py` sorts the files into the four lanes, estimates their tokens and plans one agent per chunk of about 120k tokens (at most 8, the lanes taking turns; past that, narrow by path). It also finds what a script finds for free: blocks of 6+ identical lines in two places, across folders no single agent sees together, and paths the docs name that no longer exist. You see the lanes, the agents and the tokens, and nothing runs until you say go.
2. **Audit.** One `code-health-auditor` per planned chunk, in parallel, on the standard tier. Each finding needs `path:line` evidence, what it costs, a proposed action, an effort (S/M/L) and a confidence. A guess is dropped, not reported.
3. **Report.** The findings are merged and ranked by impact over effort, marked `new` or `still open` against the last run, with the findings now `gone` listed. The report is saved to `.sdlc/.work/code-health/<date>-<HHMMSS>.md` (git-ignored, a snapshot).
4. **You pick.** A small fix becomes a line in the todo file, a bigger one a `/sdlc:start` line for you to run. A dismissed finding goes into `.sdlc/code-health-ignore.md` with your reason; commit it so the team shares it, and later runs skip it. The command never edits code.

From a shell, the scan alone: `python3 <plugin>/scripts/code_health.py [path …] --format md` (or JSON without `--format`).

Brownfield [setup](Project-setup.md) offers a first run when it finishes. Its report becomes the baseline later runs compare against.
