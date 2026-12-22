# Do the plugin's limits and prompts hold the 5.6 models back?

- **Date:** 2026-12-22. Follows [ADR 0042](../adr/0042-prompts-for-the-5-6-models.md), which left four settings to be checked.
- **Result:** no change to any of them.

| Setting | Evidence | Decision |
|---|---|---|
| Sonnet at `effort: high` | On three small tasks every level scored full marks (33 runs). On a harder one (9 runs) `high` reported about four times as many further findings as `low` | Keep |
| Review's 120 s per command | This repo's transcripts: 63 commands ran under the hook's `timeout`, none exited 124 or 137 | Keep |
| QA's 2 minutes per command, 10 per round | Two live `qa-tester` runs on Opus: all planted bugs found, every scenario run, 113 s and 165 s of commands | Keep |
| Review rounds: 2, then the user decides | Review reports kept here: round 2 passed 8 of 13, round 3 passed 4 of 6, later rounds 1 of 4 | Keep. It stops to ask and hides nothing; these reviews predate the 5.6 models |

## Effort

Mean per run, 3 runs at `low` and 4 at each other level. "Score" is hidden tests passed, or planted bugs found.

| Task | Score, every run | low | medium | high |
|---|---|---|---|---|
| `rota`: a recurrence rule with clock changes | 43/43 | $0.26, 99 s | $0.34, 154 s | $0.34, 127 s |
| `merge`: a three-way JSON merge | 45/45 | $0.18, 59 s | $0.18, 64 s | $0.24, 88 s |
| `audit`: 13 planted bugs | 13/13 | $0.13, 37 s | $0.18, 56 s | $0.22, 71 s |

These tasks are too easy to tell the levels apart.

### A harder task

17 one-token bugs (`<` for `<=`, `and` for `or`, `break` for `continue`) planted at random places in five of this
repo's hooks and scripts, about 1,800 lines, each one caught by the repo's own tests. Sonnet 5.6 audited the files
without the tests, three runs per level.

| Effort | Planted bugs found | Other findings per run | Cost | Time |
|---|---|---|---|---|
| low | 17, 17, 16 | 2.3 | $0.38 | 74 s |
| medium | 17, 17, 17 | 5.3 | $0.43 | 98 s |
| high | 17, 17, 17 | 9.0 | $0.66 | 174 s |

The other findings are in code nobody had touched, and most are real (next section). So `high` pays on the work
the standard tier does here, and dropping it to `medium` would save about a third of the cost and lose findings.

## Bugs this found in sdlc

Reproduced with `deep/repro.py` on the code of that day. All eleven are fixed since, each with a test in
`tests/test_audit_bugs.py`.

| Where | What goes wrong |
|---|---|
| `hooks/verify_freshness.py` `changed_since` | When the project root is a subfolder of the git repo, untracked files are missed |
| same | A file name with non-ASCII letters comes back quoted by git and matches no package |
| `hooks/verify_freshness.py` `exit_is_the_tests` | With no root test command, any known runner counts: `make check; pytest` records pytest's exit code as `make check`'s |
| same | A newline doesn't separate commands, so the exit code of the line after the tests counts as the tests' |
| `hooks/verify_freshness.py` `VERIFY_OPTS` | A `verify.py --json` run isn't recorded |
| `scripts/backlog.py` `table_rows` | An empty backlog table makes it read rows from the next table |
| `scripts/diff_stats.py` `grep_words` | A JS name ending in `$` finds no uses, so it is reported unused |
| same | A definition in a file with a non-ASCII name counts as its own caller |
| `scripts/diff_stats.py` `new_dependencies` | A version bump, or a `toolchain` or `replace` line in `go.mod`, is reported as a new dependency |
| `scripts/diff_stats.py` `is_comment` | After a string opened mid-line (`x = """`), the code that follows counts as comments |
| `scripts/diff_stats.py` `plan_surface` | A plan that isn't UTF-8 crashes the script |

Not a way around the limit: `hooks/prove_budget.py` mishandled `\"` inside double quotes, but then refused the command.
Fixed too, with a real one found on the way: `echo $'\'' ; sleep 900 # '` ran with no limit. Not tried: four more reports (`diff_stats.py --root`, a `red` run before Review, one exit code
for several scopes, and further forms of the ones above).

## The reworded prompts, live

The plugin at `b4b799ec` against the ADR 0042 branch, headless on Opus 5.6.

| Scenario | Old | New |
|---|---|---|
| `/sdlc:start`, a fix for two bugs in a small HTTP service (3 runs each) | all hidden checks pass; $0.75, 175 s; 1, 2 and 5 updates | all hidden checks pass; $0.73, 215 s; 3, 6 and 7 updates |
| `/sdlc:code-review` on a PR with planted bugs, `gh` replaced by a stand-in (2 runs each) | 3 findings posted; two more scored 50 and dropped; $0.98, 95 s; 15 or 16 tool calls | 4 and 6 findings posted as inline comments; $0.52, 94 s; 4 tool calls |
| `/sdlc:hookify` after a correction (4 runs each, 2 of them with `sdlc-extras`) | right rule drafted | right rule drafted |

- **Review:** a clear gain. The old cut-off dropped a real race between two workers restocking the same new sku.
- **Start:** no difference in quality. Times ran from 114 to 303 s, so the 40 s between the means is noise at this size.
- **Hookify:** no difference. The old text named an agent that can't see the conversation, but Opus 5.6 never called it
  and scanned the conversation itself. The new text is right; it did not fix a failure anyone would have seen.
- No hookify run could save its rule: writing under `.claude/` needs a person's approval.

## Larger features, live

An M feature (21 hidden checks), an L feature (24), the same L feature split into parts on request, and the M feature in
team mode, on Opus 5.6.
The harness approved the recommended option when a run stopped to ask.

| Scenario | Hidden checks, every run | Old: cost, time | New: cost, time |
|---|---|---|---|
| M | 21/21 | $5.06, 39 min; $5.41, 15 min | $3.98, 11 min; $4.94, 19 min |
| L | 24/24 | $5.18, 18 min; $4.79, 15 min | $4.74, 16 min; $4.97, 18 min |
| L in four parts | 24/24 | $5.41, 20 min | $4.98, 17 min |
| Team mode | 21/21 | $4.07, 18 min; $5.09, 28 min | $5.40, 32 min; no second run finished |

- **No loss of quality** from the new prompts. One or two runs each can't settle cost or time.
- **Review rounds work:** round 1 failed on real findings in all 16 runs. Five runs failed round 2 as well (four old, one
  new), stopped to ask, and passed round 3.
- **Parts work:** both versions made the same four parts, one commit each, then one review of the whole branch. Without
  being asked, both build this feature in one part, as the rule says.
- **Three team runs were cut off**, none by the plugin: one per version by the account's usage limit, and a new one in
  review round 1 when the machine ran low on memory. That one had already built the feature (21/21).
- **`effort: high` in team mode** was left off every builder dispatch in 2 of 6 runs, one per version. The instruction is
  the same in both. The agent files now set it, which a live run showed Claude Code honours for a plugin's agents.
- **`/sdlc:code-review` without the built-in skill** (2 runs): 5 real findings each, about $0.50.
- **`/sdlc:hookify` allowed to write** (1 run): its rules blocked a shell edit and a file edit.

### The Review hook refuses harmless commands

`hooks/prove_budget.py` refused 109 of 1,155 shell commands (9%) over these 16 runs, old and new alike, for their form and
not their length: `time` before the project's own tests, `shasum`, `git ls-tree` or `git hash-object` beside other reads,
`$(...)`, loops, a heredoc that writes a report. The agent sends each one again in another form. This does hold the
models back a little; the count of killed commands above misses it. Since loosened
([ADR 0043](../adr/0043-review-hook-reads-more-forms.md)): replayed on the same commands, 63 of 109 are still refused
(25 `$(…)`, 15 heredocs, 13 with two slow steps, 10 loops), and nothing allowed before is refused.

## Worth watching

QA's longest command took 113 s and 114 s in the two runs, close to the 120 s kill: these models put most checks in
one script. They kept inside the limit they were told about, but a slower machine could lose a whole script's output.

## Limits of this check

Few runs per cell, and small projects; only one team run of the new version finished. The effort runs were main sessions, not dispatched subagents. The transcripts and past reviews are
from this repo only. All runs together cost about $107.

The tasks, graders and per-run results are in [2026-12-22-limits-and-effort/](2026-12-22-limits-and-effort/). There,
`run.py <first> <last+1> <levels>` repeats the effort runs and `qa.py` the QA runs; both call `claude` and cost money.
`fix/audit` and `fix/qa` hold bugs on purpose. The QA project's change file was at `.sdlc/changes/holds.md` when it ran.
`deep/` holds the harder task and the live comparison: `mut.py` picks the planted bugs, `audit.py` runs them,
`live.py` compares two copies of the plugin at `deep/plug-old` and `deep/plug-new`, which you make first. A first live
trial was thrown away for faults in the harness.
