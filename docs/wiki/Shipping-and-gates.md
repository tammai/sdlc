# Shipping and gates

## 9. Skip a gate deliberately

Say `skip` or `just ship it`. The agent names the gates it's skipping, records them as a deviation in the state file, then complies.

**Skipping is allowed; skipping silently is not.** Hard stops (merge, production deploy, migrations, anything irreversible) still wait for your explicit word.

## 10. Merge and deploy

```mermaid
flowchart LR
    L["Learn"] --> C["Commit + push + PR<br/>(one shell call)"] --> CI{"CI"}
    CI -->|green| Q{{"Merge now?"}}
    CI -->|"red: code"| FX["One test-first fix"] --> CI2{"CI"}
    CI2 -->|green| Q
    CI2 -->|"still red"| YOU{{"Tells you"}}
    CI -->|"red: secret, runner, flaky"| YOU
    Q -->|merge| MG["Merge + clean worktrees"]
    Q -->|leave open| OP["PR stays open"]
    MG -.->|"separate request"| DEP["/sdlc:deploy"]
```

1. **Ship** commits code, tests and both record files on a feature branch, pushes, and opens a PR that links the change file. Without a remote, it stops with the branch ready.
2. **It stops at the PR**, with `PR <url> open, local and CI green.` and a **Merge now?** dialog. **The agent never merges without you.** On merge, the `finishing-a-development-branch.md` reference merges and cleans up worktrees. `/sdlc:clean-gone` prunes merged local branches when you ask.
3. **Deploy** is a separate request: `/sdlc:deploy [feature] [environment]`.

| Deploy step | Behaviour |
|---|---|
| Feature not shipped yet | Warns; continues only on your word |
| Deploy path | Uses the project's own (scripts, a CI job, the platform CLI). If there's none, it says so and stops |
| Production or a migration | Shows the environment, version, steps, migration and rollback command, then **waits for your yes**. A routine staging deploy doesn't wait |
| Smoke test | Always runs. On failure it offers rollback; a production rollback needs another yes |
| Record | Writes `release.md` in the work folder (version, environment, steps, smoke result, rollback). Commits it only if you ask |

## 21. The trust anchor asks for your OK

The agent can write the files that verification trusts (state, change file, baseline, config), so the trust anchor **shows you** every change to them. When the turn ends you see:

```
sdlc needs your OK: Verification anchors changed: … When you reply, Claude explains it and asks first.
```

It doesn't block the turn. With your next message, whatever it says, the agent first explains what changed and why, then asks in a `Trust anchor` dialog. It doesn't undo anything on its own.

| Reported (per current feature, `Process: 3`) | Needs your OK? |
|---|---|
| `Track:` up, or `Risk:` low → high ("Stricter process: …") | No |
| `Track:` down, `Risk:` high → low, or `Top model:`, `Base:`, `Process:` changed | Yes |
| A failing test added to `.sdlc/baseline.md` (a baseline config's `baseline` moved elsewhere isn't watched: Ship waives only what it listed at `Base:`), or the commands, `docs_dir` or Definition of Done (`done`) in `.sdlc/config.json` changed since `Base:`, or since the trust anchor first saw them when `Base:` has no config (ticking the change file's `## Definition of Done` at Ship is not a notice) | Yes |
| A line removed from the state file's `## Test lock`, or a locked test's hash changed there (a line the red step adds is not a notice) | Yes |
| `.sdlc/config.json` relaxed, with or without a feature: `mode` to advisory, a new `skip`, a lower `approval`, a guard off, a longer `review_budget`, or `models` top to `session`. Until you answer, the accepted value holds (a stricter change counts at once, without a notice) | Yes |
| Change file's acceptance criteria, `## Acceptance tests` rows, `## Must never break` lines or requirement IDs set aside in `## Out of scope` reworded, removed or added after Review started (its Why, Decisions, Failure modes and other prose are not watched) | Yes |
| Only added after Review started: a new AC, a test row for a new AC, a must-never-break line ("Stricter process: …"). A second row for an AC that had one, or a departure row, needs your OK: verify takes an AC's last row | No |
| Leaving Review without a passing full run of the current code, or with code changed since that run | Yes |
| Leaving Review while a review's latest report says `VERDICT: FAIL`, unless a `waived round <N>` deviation covers it | Yes |
| `verify records disagree`: `verify.json` differs from the hook's copy, or is missing/damaged | Yes |
| A feature stops being active other than by finishing (paused, state file deleted) | Yes |
| The trust anchor's own record is damaged | Yes |

**What to do:** read it, then answer the agent's `Trust anchor` dialog. If the change is right, accept it; the message after the one that brought the dialog accepts it too. If not, say so and have it put back ([R19](Troubleshooting.md#r19-a-trust-anchor-notice-asks-for-your-ok)).

**Autopilot** won't start a session while a notice is open; its JSON `stopped` reason quotes the notice. Accept it in a normal session (answer the dialog, or send two messages), then rerun.

## Who decides what

```mermaid
flowchart LR
    subgraph You["You decide (always asked)"]
      Y1["Approval before Build: high-risk M, L on doubt"]
      Y2["Review choice: high-risk M, L on doubt"]
      Y3["Added scope · disputed high finding · CI red after one fix"]
      Y4["Merge · production deploy · DB migration · anything irreversible"]
    end
    subgraph Agent["The agent decides (you can override)"]
      A1["Track and risk"]
      A2["Whether to ask before writing the record"]
      A3["How the build runs"]
      A4["Fixing highs, one CI fix"]
    end
```

**Also yours** (not a stop, but only you can do it):

| Decision | How |
|---|---|
| Running setup, the stack, the recorded commands | You approve |
| Each audit batch, each AI-config migration | Approve, edit or drop |
| Upgrade: edited plugin files, new workflows, migrations | Per file / per migration |
| Adding a failure to the baseline | Recorded as a deviation |
| Waiving a high finding | Recorded as a deviation |
| Skipping a gate | Recorded as a deviation |
| Design-system changes a reviewer proposes | You decide |
| Accepting a trust-anchor notice | Your answer to its dialog, or your message after the one that brought it |

**The agent's calls:**

| Decision | Rule |
|---|---|
| Track and risk | Proposed; you can override |
| Ask before writing the record? | Asks when what, why or how is unclear |
| How the build runs (inline, parts, parallel) | Written in the state file; shown at the approval when there is one |
| Reviews on S | Fixed trigger list (`s-track.md` step 5); none unless one fires |
| Reviews on low-risk M, L without doubt, autopilot, headless | The triggered reviews / the recommendation, logged |
| Verify verdict | The latest `verify.py` run on the current code |
| Fixing high findings, and one CI fix | Without asking |
