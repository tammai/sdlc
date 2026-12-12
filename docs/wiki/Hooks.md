# Hooks

Hooks run automatically on Claude Code events. Most only warn. The ones that can **block** are shown below, by phase.

```mermaid
flowchart LR
    subgraph Always["Any phase"]
      H1["hookify: your rules (warn/block)"]
      H2["model-router: denies a wrong model"]
      H3["role-guard: reviewers can't edit"]
      H4["trust-anchor: shows changes to what verification trusts"]
    end
    subgraph Build["Stage 2 · Build"]
      H5["stuck-turn: nudge after 3 identical failures"]
    end
    subgraph Review["Stage 3 · Review"]
      H6["verify-freshness: no turn end on stale tests"]
      H7["prove-budget: 120 s limit per command (config review_budget)"]
      H8["review-rounds: holds after the last failed round"]
    end
```

In an **advisory** repo (`"mode": "advisory"`, [ADR 0030](../adr/0030-modes-and-skips.md)) every hook below stays silent, except a workbench's read-only guard and watch; the trust anchor still says once that the repo moved to advisory.

| Hook | Events | Does |
|---|---|---|
| **hookify** | PreToolUse, UserPromptSubmit, Stop | Runs rules from `.claude/hookify.*.local.md` (personal) and `.claude/hookify/*.md` (team); each rule warns or blocks. Started above sdlc repos or in a workbench: also applies each repo's rules there, and denies writes into a read-only repo (`write: false`), naming its owner, by an edit tool or a Bash, PowerShell or Monitor command. Spec-backed repo (`acceptance/manifest.json`): denies **everyone** any edit of a recorded acceptance test or the manifest, whether by an edit tool or a shell write (redirect, `tee`, `sed -i`, `cp`/`mv`, `rm`, `truncate`, `git checkout`/`restore`, PowerShell write cmdlets) |
| **security-guidance** (a companion plugin, not sdlc's) | its own | Anthropic's plugin, turned on by setup ([ADR 0041](../adr/0041-security-guidance-from-upstream.md)): pattern warnings on edits, a model review of each commit and push, a search of commits for live keys. Its turn-end review is off (`ENABLE_STOP_REVIEW=0`). sdlc keeps Monitor from running a commit or push, which would skip that review |
| **verify-freshness** | PostToolUse, PostToolUseFailure (Bash, PowerShell, edits), Stop | Stage 3: tracks whether tests are stale or fresh and blocks the turn end on stale. Stages 2–3: keeps its own copy of each `verify.py` run ([how](Verification.md#the-freshness-hook)) |
| **read-only-watch** | SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, PostToolUseFailure, Stop | Workbench: keeps each read-only repo as sdlc first saw it (files, local commits, branch refs, push URLs). A difference is reported and blocks Stop, in later sessions too, until it's undone or you send `accept read-only <repo>`; undoing a change you accepted, back to how sdlc first saw the repo, is taken silently. A repo made writable or removed in `workbench.json` is reported the same way, and `"workbench": false` doesn't turn the watch or the guard off once it has looked. A backstop behind role-guard |
| **prove-budget** | PreToolUse (Bash, PowerShell, Monitor) | Stage 3: wraps non-project commands in `timeout -k 5 <budget>` (tool timeout the budget plus 10 s); the budget is 120 s unless config `review_budget` sets it (a longer one only once you accepted the trust anchor's notice). Quick reads (`git status`/`log`/`diff`/`show`/`branch`/`remote`, `tail`, `head`, `cat`, `wc`, `ls`, `grep`, `sed -n <lines>p`), the plugin's own `state.py`, `review_report.py` and `diff_stats.py`, and a step already under `timeout -k 5 <n>` within the budget run unwrapped, and a command left as it is gets no hook output (auto mode would review a rewritten one again). Ship's one call (`ship.py` + `git commit` + `git push` + `gh pr create`) runs whole. Refuses what can't be wrapped (loops, subshells, two slow steps), plus `run_in_background`, Monitor and PowerShell for such commands. The project's own commands are untouched |
| **session-status** | SessionStart | In a repo with `.sdlc/`: one context line with setup state, drift, the feature's file paths, the remote, team rules and active features, so no `scaffold.py status` call is needed. Claude Code only |
| **model-router** | PreToolUse (Agent, Task) | While a feature is active: denies a dispatch with no model (unless its tier is `session` in config `models`, or the agent only reads: Explore, Plan, code-explorer), with `haiku`, with Fable unless config `models` or `Top model: fable` chose it, or below its tier's floor: a review agent or team mode's analyst below the top tier (Opus by default; with config `team`, even before the feature's state file exists), another dispatch below the standard tier. Logs each dispatch to `.sdlc/.work/dispatches.jsonl` ([R18](Troubleshooting.md#r18-a-subagent-dispatch-is-denied-by-the-model-router)) |
| **trust-anchor** | Stop, UserPromptSubmit, PostToolUse (AskUserQuestion) | Reports changes to what verification trusts, and blocks once until you accept ([what it reports](Shipping-and-gates.md#21-the-trust-anchor-stopped-me)). Changes that only add checks are shown without blocking |
| **review-rounds** | PreToolUse, UserPromptSubmit, PostToolUse (AskUserQuestion) | After the last allowed round (2 by default; config's `review_rounds`, 2 to 3) whose latest verdict still fails (and isn't waived), denies every edit, command, subagent and skill except a reviewer's report and a test run, until you answer the `Review cap` question. Each answer or message allows one more round, except `/sdlc:setup review-rounds <n>`, which sets the cap and writes it to config. A lower cap applies at once; a higher one applies to features started after it's committed, or at once when you type the command. It keeps the highest round seen, so deleting a report doesn't reset it ([R20](Troubleshooting.md#r20-every-edit-and-command-is-denied-after-a-review)) |
| **stuck-turn** | PostToolUseFailure (Bash, PowerShell), UserPromptSubmit | Stage 2: when the same command fails the same way 3 times in one turn (digits ignored), adds one note telling the agent to stop retrying and use `sdlc:systematic-debugging`. Fires once per turn and never blocks. Silent outside Build, under the round cap, and for subagents. Claude Code only. The idea comes from microsoft/TokenEconomizer |
| **guarded-changes** | UserPromptSubmit, PostToolUse (AskUserQuestion) | Records your Allow for the guarded changes verify listed (the answer Allow to `Allow change` naming them, or a typed `allow`), which verify needs under config `guards.dependencies` or `guards.lint_config`. Prints nothing |
| **plan-approval** | UserPromptSubmit, PostToolUse (AskUserQuestion) | Records your approval of a plan waiting at Define (the answer Approve to `Approve plan`, or a typed `approve <feature>`), which `state.py advance 2` needs under config `approval` `ml` or `always`; and your approval of a queue item (Approve to `Approve item`, or a typed `approve Q-<n>`), which `intake.py` needs to run it. Prints nothing |
| **user-answer** | PreToolUse (AskUserQuestion) | While a feature is active, or for an `Approve item` question: denies a question dialog with pre-filled answers and records the rest, so trust-anchor and review-rounds accept only real answers |
| **memory-sync** | PostToolUse (Write, Edit, MultiEdit) | In a project with `.sdlc/` (advisory too): copies a lesson written to Claude Code's auto-memory (`projects/<slug>/memory/*.md`) into `knowledge/memory/` and lists it under `## Memory` in `knowledge/index.md`, so it's committed with the work, and tells the agent where it went. A `user` memory (your own setup) and the `MEMORY.md` index aren't copied |
| **role-guard** | PreToolUse (file tools) | Reviewers (`sdlc-extras:` ones too) and code-explorer can't edit anything except their report under `.sdlc/.work/findings/`. qa-tester can't read or search code. In team mode the analyst writes only a feature's change file, state file and work folder and objects.md (not config, the hooks' records or the shared docs), the builder never the change file (by any spelling), a reviewer's report or a state file, the releaser no product code. Bash stays open. Above sdlc repos, each path is judged against its own repo |

**Python:** every hook finds Python through `bash hooks/sg-python.sh` (which skips the Microsoft Store stub), then starts that Python directly. `SDLC_HOOK_TIMES=1` logs each hook's time ([R10a](Troubleshooting.md#r10a-hooks-feel-slow)). `/sdlc:doctor`'s "hook python" check runs the launcher.

**Extras:** `sdlc-extras` adds the Ralph loop's Stop hook, active only while `/sdlc-extras:ralph-loop` runs.

**Other agents:** in Codex, Cursor and the Antigravity CLI, `hosts/hook.py` runs hookify, verify-freshness, read-only-watch, trust-anchor, review-rounds, plan-approval (a typed `approve <feature>`) and guarded-changes (a typed `allow`) on that agent's events (in Codex, after you trust them in `/hooks`; [spec 11](../specs/11-multi-agent.md)).
