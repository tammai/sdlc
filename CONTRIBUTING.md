# Contributing

How the plugin is laid out, how to run and test it from a checkout, and how to ship a change. User docs are the [wiki](https://github.com/tammai/sdlc/wiki), written in [`docs/wiki/`](docs/wiki/README.md); maintainer procedures (releases, the smoke test) are in the [runbook](docs/runbook.md); why things are built the way they are is in the [ADRs](docs/adr/README.md); what the plugin must do is in the [PRD](docs/prd.md) and the per-capability [specs](docs/specs/README.md), each requirement tied to the test that proves it.

## Layout

```
sdlc/
├── .claude-plugin/
│   ├── plugin.json          name, version (repos record it at setup and upgrade), homepage, repository
│   └── marketplace.json     marketplace entries for /plugin install: sdlc, sdlc-extras and sdlc-stepper
├── .claude/CLAUDE.md, .claude/rules/   notes for contributors to this repo (a plugin's root CLAUDE.md is never loaded)
├── .codex-plugin/, .agents/plugins/, .cursor-plugin/, plugin.json, hooks.json, hosts/
│                            Codex, Cursor and Antigravity manifests, Cursor agents, hosts/skills (the commands as skills)
│                            and hosts/<host>/hooks.json, root hooks.json (Antigravity's): built by scripts/hosts.py, never edited;
│                            `hosts.py dist antigravity` builds Antigravity's install copy. hosts/hook.py and hosts/cursor/hook.ps1 (hand-written) run
│                            the hooks under Codex, Cursor and Antigravity
├── agents/                  subagents: code-reviewer, ui-reviewer, qa-tester, code-explorer, pr-test-analyzer, silent-failure-hunter, code-health-auditor; team mode's analyst, builder, releaser
├── commands/                slash commands (/sdlc:start, setup, upgrade, eject, doctor, code-health, status, prune, deploy, intake, observe, context-diet, review-pr, …)
├── skills/                  skills; orchestrator/ is the conductor (a short router plus one reference per track: s-track for S,
│                            flow plus a file per phase for M and L; review-brief, backlog-slices, ui-work when named), setting-up-projects/ runs setup/upgrade/eject
│                            (references/trimming-context.md: /sdlc:context-diet; design-mode.md: the design step and
│                            /sdlc:setup design; workbench.md: greenfield with two or more apps, one repo per app;
│                            separated.md: a private workbench around one codebase that holds nothing of sdlc;
│                            stacks.md: the preferred stacks greenfield proposes from); managing-knowledge/references/ holds
│                            claude-md-improver.md and its folder; project-constitution/references/stack-principles.md
├── hooks/
│   ├── hooks.json           which script runs on which event; every hook starts the Python sg-python.sh remembered, else sg-python.sh
│   ├── verify_freshness.py  Review (Stage 3) stale/fresh test tracking, and its own copy of verify.py runs (original)
│   ├── read_only_watch.py   a workbench's read-only repos: any change since the session's first look is said (original)
│   ├── model_router.py      checks each subagent dispatch's model (every review on opus), logs dispatches (original)
│   ├── role_guard.py        keeps the plugin's agents to their role's file access; reviewers write only .sdlc/.work/findings/ (original)
│   ├── prove_budget.py      kills non-project shell commands at 120 s (config `review_budget`) in Review (Stage 3), no background runs (original)
│   ├── session_status.py    SessionStart: the sdlc setup, paths and active features in one line (original)
│   ├── trust_anchor.py      shows the user changes to what verification trusts (original)
│   ├── review_rounds.py     when the last review round (config's `review_rounds`, default 2) still fails on a high, holds every edit and command until the user replies (original)
│   ├── memory_sync.py       a lesson written to Claude Code's auto-memory is copied into knowledge/memory/ and indexed (original)
│   ├── stuck_turn.py        the same shell failure three times in one Build turn: one nudge to systematic-debugging (original, idea from TokenEconomizer)
│   ├── user_answer.py       records the user's AskUserQuestion answer, which lifts the trust-anchor, review-cap, plan-approval and allow-change gates; denies pre-filled answers (original)
│   ├── doctor_table.py      Stop: a turn that ran doctor.py --format md and didn't copy its table into the reply is sent back once (original)
│   ├── plan_approval.py     Define's stop before Build: `advance 2` waits for the user's `Approve plan` answer or typed phrase; also records `approve Q-<n>` for the queue (original, ADR 0031)
│   ├── guarded_changes.py   holds an edit to a guarded file until the user's `Allow change` answer (original, ADR 0032)
│   ├── secrets_guard.py     denies reads and recursive searches that would print a local .env or .dev.vars into chat (original)
│   ├── free_drive.py        an advisory repo's prompt sentence, commit gate on the tests, one review on a sensitive diff, summary (original)
│   ├── work_loss.py         asks before rm -r, reset --hard or clean removes uncommitted work from before the session (original)
│   ├── secrets_commit.py    denies a commit that would add a local .env or .dev.vars git doesn't track yet (original)
│   ├── call_cwd.py          keeps the folder a shell call started in, for the hooks that run after it (original)
│   ├── pretooluse.py, stop.py, userpromptsubmit.py   hookify entry points (vendored; pretooluse.py also runs the sdlc guards)
│   ├── hookify_run.py       the one hookify event run those three entry points share (patch on vendored)
│   ├── sg-python.sh         the launcher that starts every hook with a working Python 3 (vendored from security-guidance, patched)
│   ├── git_commands.py, reporesolve.py   which commands commit or push, and the directories a command works in (vendored from security-guidance, trimmed)
│   ├── sdlc_scopes.py       the project's scopes, read one way by scripts and hooks; the workbench manifest, ## Repos and ## PRs (original)
│   ├── sdlc_layout.py       where a feature's state lives, new layout or old, read one way by hooks and scripts (original)
│   ├── gitq.py              the one way hooks and scripts run git: `core.fsmonitor=false`, UTF-8, never raises (original)
│   └── globmatch.py         committed globs (security areas, rule paths) matched in bounded time (original)
├── core/                    hookify rule loader and engine (vendored, patched; see NOTICE.md)
├── knowledge/               this repo's own knowledge, same 3-tier spec as projects (sdlc:managing-knowledge)
├── scripts/
│   ├── scaffold.py          setup/upgrade/eject bookkeeping: lock, file classes, commands, CI generator
│   ├── doctor.py            read-only health check
│   ├── code_health.py       /sdlc:code-health's facts: lanes, cost and agent plan, duplicate and stale-path leads (original)
│   ├── diff_stats.py        review facts for Review, Public Surface check
│   ├── brief.py             everything Define reads before the code, printed in one call when a request is sized
│   ├── verify.py            Build's one proof command: verify plan, each AC's red record and test (from the change file), drift against the state file's plan; the test lock (M, L and spec-backed); in a spec-backed repo recorded acceptance tests; `red` (`--at`), `status`, `trace`
│   ├── hosts.py             builds the other agents' manifests from .claude-plugin/ and agents/, and commands/start.md's body from
│   │                        skills/orchestrator/SKILL.md (edit the skill, run `hosts.py build`; CI checks them)
│   ├── backlog.py           the next ready part of a feature's backlog.md
│   ├── state.py             every state change in one call: state.md plus the control contract (beside it, git-ignored)
│   ├── ship.py              Ship's one command: reuses or reruns verify, advances to Stage 4, branches, stages the change, writes the commit message; in a workbench each repo in merge order, and `--status` for the PRs
│   ├── security_signals.py  what a diff's added code does that fires a security review: endpoint, SQL, auth, shell (original)
│   ├── review_report.py     writes a review report from rated findings (the built-in code review, the dependency audit) with the VERDICT line their ratings give
│   ├── autopilot.py         runs a backlog one fresh headless claude session per part, or (`--queue`) approved queue items one at a time (opt-in)
│   ├── intake.py            the closed loop's queue (spec 14): collect, add, set, block, next, start, done
│   ├── observe.py           checks a merged feature against its record (spec 14): due, run
│   ├── capabilities.py      the living spec (#73): checks and merges a change's ## Capabilities at Ship
│   ├── objects.py           the domain model (spec 13): checks objects.md, and a change's ACs against its Avoid list
│   ├── problems.py          one problem's shape for --json output: severity, code, message, target, fix (#76)
│   ├── prune.py             lists and deletes merged features' working files (/sdlc:prune)
│   ├── context_diet.py      per-source estimate of what Claude Code lists every call (/sdlc:context-diet)
│   ├── spec_lock.py         an rspec spec's criteria lock and the spec-backed switch (spec_backed_repo)
│   └── contracts/v1/        shared contracts v1, vendored byte-identical from product-rebuild (never edited here; MANIFEST, -text)
├── templates/
│   ├── change-template.md   the feature's record for people, its change file (Define, Review)
│   ├── objects-template.md  the domain model's objects.md, when config's objects is on (spec 13)
│   ├── plan-template.md     a part's plan-B<n>.md (work split into parts)
│   ├── prd-template.md            the project's product doc (setup's prd step)
│   ├── constitution-template.md   the constitution
│   ├── backlog-template.md  a feature's backlog of parts (orchestrator)
│   ├── queue-template.md    the closed loop's queue (intake.py)
│   ├── design-system-template.md   setup's design-system step (UI projects)
│   ├── knowledge/           OKF templates for tier 2/3 knowledge
│   └── project/             what setup places in a repo: config defaults, rules/, advisory/ (advisory mode's rule), hookify/, lint/, ci/ (contract check, invariants), monorepo/, agents/ (the AGENTS.md workflow section), baseline.md, conventions/<stack>/<area>.md (rendered by Define on first touch)
├── migrations/              <version>-<slug>.md steps that /sdlc:upgrade applies to project-owned files
├── examples/hookify/        sample rules
├── plugins/sdlc-stepper/    the optional stepper bar (a Claude Code hooks module in TypeScript: hooks/register.tsx,
│                            hooks/sdlc.ts, hooks/desktop.ts, hooks/hooks.json, types/, tests/ for `claude plugin test`), version bumped with sdlc's
├── plugins/sdlc-extras/     the optional companion plugin, same marketplace, version bumped with sdlc's (vendored):
│                            commands/ ralph-loop, cancel-ralph, ralph-help, hookify-list, hookify-configure, hookify-help;
│                            agents/ conversation-analyzer, type-design-analyzer, comment-analyzer, code-simplifier, feature-reviewer;
│                            hooks/hooks.json and hooks/stop-hook.sh (the Ralph Stop hook) and scripts/setup-ralph-loop.sh
├── tests/                   stdlib unittest suite (helpers.py + one file per hook or script)
├── .github/workflows/ci.yml the suite on Linux, plus `claude plugin validate` (for sdlc and sdlc-stepper) and `claude plugin test plugins/sdlc-stepper`, on push and PR
├── .github/workflows/wiki.yml, .github/scripts/wiki_sync.py   publish docs/wiki/ to the GitHub wiki on push to main; `wiki_sync.py check` finds broken links
├── .github/workflows/dist.yml, .github/scripts/dist_build.py, .github/dist-allowlist.txt   the `dist` branch: on each `sdlc--v*` tag, the files the three plugins need to run (about a third of the tracked files), committed on top of it; on PRs and main, `dist_build.py check` fails when a kept file names a dropped one
├── docs/
│   ├── wiki/                the user docs, one file per wiki page (wiki.yml publishes them; guidebook.md and playbook.md point there)
│   ├── runbook.md           maintainer procedures; track-matrix.md (which step runs on which track)
│   ├── prd.md               product requirements
│   ├── specs/               one spec per capability, requirements tagged [enforced]/[instructed]/[vendored]
│   ├── adr/                 architecture decision records
│   ├── sdlc/                this repo's own sdlc records (it runs sdlc on itself, state in .sdlc/); backlog.md
│   ├── audits/              dated reviews and benchmarks of the pipeline
│   ├── assets/              banner, cover and social images
│   └── diagrams/
├── licenses/                third-party license texts
├── CHANGELOG.md  NOTICE.md  LICENSE  README.md
```

Vendored: what `NOTICE.md` lists under each upstream, with the changes it names. Everything else is original to this plugin (MIT, `LICENSE`): among them the orchestrator, setting-up-projects and managing-knowledge skills, the hooks marked (original) above, every script in `scripts/`, `templates/project/`, `migrations/`, `plugins/sdlc-stepper/`, `tests/` and `docs/`.

## Dev loop

```bash
claude plugin validate .                          # manifest and components parse
claude --plugin-dir .                             # load this checkout for one session
py -3.10 tests/run_parallel.py                    # full suite in parallel, stdlib only, once, on Python 3.10 (macOS/Linux: python3.10)
py -3.10 tests/run_parallel.py test_ship          # only modules whose name contains test_ship
python3 scripts/doctor.py --format md             # health check against the current repo
```

- Tests must pass on Python 3.9 (macOS's system `python3`) as well as current versions: no `match`, no `X | Y` type unions, stdlib only.
- Each test runs a hook or script as a subprocess against a throwaway project directory, the way Claude Code runs them. Add a test with every behavior change; a bug fix starts with a failing test.
- `claude plugin test` doesn't apply: it only runs TypeScript hook modules.

## Making changes

| Change | Also update |
|---|---|
| A phase, gate or track | `skills/orchestrator/SKILL.md`, then the files in the [runbook table](docs/runbook.md#add-or-change-a-phase-rule) |
| Anything a set-up repo receives (`templates/project/`, generated CI, config defaults) | `tests/test_project_templates.py`; a migration if projects own the affected file (see Releasing) |
| A decision about how the plugin works | a new ADR in `docs/adr/` (never rewrite an accepted one) |
| User-visible behavior | `README.md`, the relevant wiki page in `docs/wiki/`, the capability's spec in `docs/specs/`, and `CHANGELOG.md` under Unreleased |
| Vendored code | re-copy from upstream, re-apply the renames (`superpowers:` → `sdlc:`, paths → `.sdlc/`) and the patches listed in `NOTICE.md`, record the upstream commit you compared in its "Upstream sync record", run the tests |

### Stale-docs audit

After adding or changing a plugin feature (a hook, command, skill, agent, script, state.md field or rule), and before calling it done:

1. List the names the change adds or renames (file names, hook names, fields, commands, phrases it replaces).
2. Grep each across `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `knowledge/`, `.claude/rules/`, `docs/` (the wiki pages in `docs/wiki/`, runbook, prd, specs, ADRs) and the `<desc>` and labels of `docs/diagrams/*.svg`. Also grep the old wording the change replaces.
3. Check the lists that enumerate the plugin: the README Commands table, the wiki's Hooks table (`docs/wiki/Hooks.md`), Commands table and `state.md` block (`Where-things-live.md`), the CONTRIBUTING layout tree and "Original to this plugin", the Troubleshooting procedures (`docs/wiki/Troubleshooting.md`), the runbook's "Add or change a phase rule" table, the prd capability table, and the spec's Source line, requirements and Known gaps.
4. Fix what's stale, or name what you left (e.g. an SVG that needs relayout) in your report.

Keep it lean: the plugin's own code-style rule applies here too (why-only comments, the smallest change that works, no abstraction without a second use).

## Releasing

Follow [Release a new version](docs/runbook.md#release-a-new-version) in the runbook: tests and validate, bump `version`, add a migration if projects need one, move the changelog notes under the version, distill the cycle's lessons with `sdlc:managing-knowledge` (`CLAUDE.md`, `.claude/rules/`, `knowledge/`), run the stale-docs audit once more over the whole release (docs, descriptions and every diagram's `<desc>` and labels), commit on a `release/<version>` branch, pass the [smoke test](docs/runbook.md#smoke-test-before-a-release) in real sessions, merge it through a PR once CI is green (`main` takes no direct pushes), then `claude plugin tag . --push` on the merge commit and publish the GitHub release with `gh release create`. Asked to release, the agent does all of it.
