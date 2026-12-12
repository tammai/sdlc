# sdlc runbook

Maintainer procedures: tests, vendored code, releases, the smoke test, phase rules and the setup internals. For users, install, the health check and the fixes (R1–R20) are in the wiki: [Install](https://github.com/tammai/sdlc/wiki/Install), [Health check](https://github.com/tammai/sdlc/wiki/Health-check), [Troubleshooting](https://github.com/tammai/sdlc/wiki/Troubleshooting). The layout and dev loop are in [CONTRIBUTING](../CONTRIBUTING.md).

## Maintenance

### Run the tests

```bash
py -3.10 tests/run_parallel.py   # once, on Python 3.10 only (macOS/Linux: python3.10)
```

Stdlib only; they must pass on Python 3.9. Each test runs a hook or script as a subprocess against a throwaway project. `run_parallel.py` runs the same tests as `-m unittest discover -s tests -t tests`, one job per test class on every core, each worker with its own temp, plugin-data and security-state folders: about 2 minutes on a 16-core Windows machine against 12 one at a time. `-j N` sets the workers; a name argument runs only matching modules. Run after any hook change and after updating vendored code. `claude plugin test` doesn't apply: it only runs TypeScript hook modules.

### Update vendored code

Sources and licenses are in `NOTICE.md`.

1. Re-copy the listed upstream files.
2. Re-apply the documented renames (`superpowers:` → `sdlc:`, paths → `.sdlc/`) and the patches listed under "Modified" in `NOTICE.md`.
3. Run the tests. The hookify and ralph tests exist to catch exactly those regressions.
4. Update `NOTICE.md` if you added or removed vendored files or patches.

Claude Security is not bundled (its license reserves all rights); install it separately.

### Develop locally

For changes to the plugin itself, run it from a checkout instead of the marketplace copy: `claude plugin validate .` checks the manifest and components parse, `claude --plugin-dir .` loads it for one session. The dev loop and layout are in [CONTRIBUTING](../CONTRIBUTING.md).

### Release a new version

When the maintainer says "release", the agent runs every step below through to the published GitHub release: bump, changelog, docs, commit, PR, CI, merge, tag and release. It doesn't stop to hand a step back or to ask before each one. It stops only when a step fails, or for a decision only the maintainer can make (a failing **must** item, a version number the changelog doesn't settle). `main` accepts changes only through a pull request, and the `protect tag` ruleset lets only repository admins create tags.

1. Run the tests and `claude plugin validate .`, and check that CI (`.github/workflows/ci.yml`) is green on the last pushed commit.
2. Bump `version` in `.claude-plugin/plugin.json` and, to the same number, in `plugins/sdlc-extras/.claude-plugin/plugin.json` and `plugins/sdlc-stepper/.claude-plugin/plugin.json` (`test_marketplace` fails while they differ), then run `python3 scripts/hosts.py build` so the Codex, Cursor and Antigravity manifests carry it too (the suite's `hosts.py check` test fails while they differ). Repos record this number at setup and upgrade, so every release that changes project files needs a new one.
3. Move the `Unreleased` notes in `CHANGELOG.md` under `## <version> — <date>`, and update the README and the wiki pages in `docs/wiki/` if commands, phases, configuration or requirements changed.
4. If the release changes files that live in projects:
   - templates of generated or seeded files: nothing to do, `/sdlc:upgrade` regenerates or replaces them;
   - anything a project owns (required commands, config keys, knowledge layout, renamed paths, ignore patterns): add `migrations/<version>-<slug>.md` with frontmatter `version`, `summary` and, if old plugins must stop, `min_plugin_version`, then the steps in prose.
5. **Distill knowledge** with `sdlc:managing-knowledge` (`CLAUDE.md` ≤ 60 lines, `.claude/rules/<area>.md` with `paths:`, `knowledge/` linked from `knowledge/index.md` and logged in `knowledge/log.md`). Sources: the changelog notes, `git log <last tag>..HEAD` (fix commits especially), smoke-test and review findings, and corrections made more than once. Run its "File a lesson" steps for each durable lesson, then its Audit. Decisions about how the plugin works go to `docs/adr/`, procedures to this runbook, and anything corrected twice and checkable becomes a test or guardrail. `python3 scripts/doctor.py` checks the CLAUDE.md budget and the index links.
6. **Stale-docs round over the whole release:** run the [stale-docs audit](../CONTRIBUTING.md#stale-docs-audit) once more, now for everything since the last tag, not one change. List the names the release added, renamed or removed (`git diff --stat sdlc--v<last>..HEAD`, `git log sdlc--v<last>..HEAD --oneline`, the changelog section), then grep each, and the wording it replaces, across `README.md`, `CONTRIBUTING.md`, `knowledge/`, `.claude/rules/`, `docs/` (the wiki pages in `docs/wiki/`, runbook, prd, specs, ADRs), the plugin and marketplace descriptions (`.claude-plugin/*.json`, then `python3 scripts/hosts.py build`), and every diagram in `docs/diagrams/*.svg`: its `<desc>` **and** its visible labels (render it, [rendering SVG diagrams](../knowledge/gotchas/rendering-svg-diagrams.md)). Fix what's stale; a diagram that needs relayout rather than a text edit goes in the changelog's notes as a known gap. Commit as `docs: stale-docs round for <version>`.
7. On a branch `release/<version>`, commit (`release: sdlc <version>`), then run the [smoke test](#smoke-test-before-a-release) against that commit, scoped to what the release touches and in parallel. Every **must** item has to pass. Skip it only when the maintainer says so, and say in the changelog section that it wasn't run.
8. Push the branch and open a PR to `main` (`gh pr create --base main --head release/<version> --title "release: sdlc <version>"`). Wait for CI (`gh pr checks <n> --watch`), then merge it with a merge commit (`gh pr merge <n> --merge --delete-branch`) and fast-forward local `main` (`git pull --ff-only`).
9. On the merge commit: `claude plugin tag . --dry-run`, then `claude plugin tag . --push` (creates and pushes `sdlc--v<version>`; `-f` if unrelated files in the working tree are uncommitted).
10. Publish the GitHub release; the tag alone doesn't make one. As the `tammai` account (`gh auth switch -u tammai`), with the version's changelog section as the notes:
   ```bash
   v=<version>; awk -v v="$v" '/^## /{p=($2==v);next} p' CHANGELOG.md > notes.md
   gh release create "sdlc--v$v" --verify-tag --title "sdlc $v" --notes-file notes.md --latest; rm notes.md
   ```
   Users get the new version by updating the marketplace and the plugin from `/plugin`, then run `/sdlc:upgrade` in each repo.
11. The tag starts the `dist` workflow, which rebuilds the `dist` branch from the tag's tree with `.github/dist-allowlist.txt` and commits it as `dist: sdlc <version> from sdlc--v<version>`. Check that the run passed and the branch has that commit. A file the plugins newly read at run time goes in the allowlist in the same PR that adds it: the check fails while a kept file names one the allowlist leaves out. To rebuild by hand: Actions → dist → Run workflow, with the tag.

### Benchmark a release

`bench/` compares the previous release, the candidate and plain Claude Code on four fixed features ([bench/README.md](../bench/README.md)). It spends real money through `claude -p`, so it is never part of the suite. Needs `claude` logged in, node and pnpm (the first install on a machine needs the network).

1. **Before each release, the release tier:** 3 runs per feature and arm, objective metrics only, about $15.
   ```bash
   python3 bench/bench.py check-features                      # the features are sound before money is spent
   python3 bench/bench.py plan --previous sdlc--v<last> --candidate HEAD               # schedule and estimate
   python3 bench/bench.py run  --previous sdlc--v<last> --candidate HEAD --out ~/sdlc-bench/<version> --yes --max-cost 25
   python3 bench/bench.py score  --out ~/sdlc-bench/<version>   # mutation score, hidden and existing tests, lines changed
   python3 bench/bench.py report --out ~/sdlc-bench/<version>   # the verdicts: report.md and results.json
   ```
2. **For cost or quality work** (a BENCH item, a change aimed at tokens or review rounds), the full tier: `--tier full` on `plan` and `run`, 5 runs per cell and judging, about $60; give `--max-cost` about 1.5 times the estimate. Between `score` and `report`, judge: `python3 bench/bench.py judge --out ~/sdlc-bench/<version> --yes` (candidate against previous, two judge models; it prints the number of calls and starts none without `--yes`).
3. `--max-cost` starts no new run once that many USD are spent (runs already going finish); run the same command again, with a higher cap if needed, and it resumes from `runs.jsonl`. `score` and `judge` resume the same way.
4. Results go to the `--out` folder (default `<tmp>/sdlc-bench/<previous>-vs-<candidate>`): `plan.json`, `runs.jsonl` (one line per run), `setups.jsonl` (each version's `/sdlc:setup` and whether it worked, apart from the runs' cost), `scores.jsonl` (one line per scored run), `judgments.jsonl` (full tier), `results.json` (every number the report shows), `report.md` and the run folders. Keep it outside the repo.
5. **What to quote** from `report.md` in the changelog's notes: the folder name; the two refs and their commits; per feature, the three verdicts (cost, wall time, mutation score) with the median change and the mutation difference with its interval, saying `no call` where it says so; the outcome counts (finished, stopped by gate, failed) and how many mutation scores were `n/a`; for the full tier, the judged-quality line (a call only when κ ≥ 0.6); and the thresholds file's blob hash. Check the Setups table first: a failed setup means its sdlc runs are not comparable. Quote nothing from a verdict that says `no call`, and say when a cost came from the result JSON instead of the transcripts.

### Smoke test before a release

The test suite runs hooks and scripts as subprocesses; this checks the installed plugin in real sessions, which the suite can't. Run only the parts the release touches, at the same time, so it takes about 15–25 minutes (the groups run side by side, so the longest group sets the time); one agent running all of A–H in sequence took 78 minutes for 3.7.0.

**Scope.** A and B run on every release. Each other part runs when `git diff --name-only sdlc--v<last>..HEAD` touches what it covers; a major version runs them all. Say in the changelog which parts ran and why the others didn't.

| Part | Runs when the release touches |
|---|---|
| C greenfield setup | `skills/setting-up-projects/`, `scripts/scaffold.py`, `scripts/context_diet.py`, `templates/`, `commands/setup.md`, `commands/context-diet.md` |
| D guardrails | `hooks/pretooluse.py`, `hooks/memory_sync.py`, `hooks/userpromptsubmit.py`, `skills/hookify/`, `core/`, hookify templates in `templates/` |
| E feature flow | `skills/orchestrator/`, `commands/start.md`, `scripts/state.py`, `verify.py`, `brief.py`, `ship.py`, `review_report.py`, `diff_stats.py`, `backlog.py`, any hook not named in D or F, `agents/` |
| F security companion | the `security-guidance` entry in `templates/project/config.defaults.json`, `enable-plugin` in `scripts/scaffold.py`, the `security-guidance` check in `scripts/doctor.py` |
| G brownfield setup | what C covers, and the baseline in `scripts/verify.py` |
| H upgrade and eject | `scripts/scaffold.py`, `migrations/`, `commands/upgrade.md`, `commands/eject.md`, `templates/` |
| K workbench | `hooks/read_only_watch.py`, `hooks/role_guard.py`, `hooks/sdlc_scopes.py`, `hooks/sdlc_layout.py`, the workbench parts of `scripts/scaffold.py`, `state.py`, `verify.py`, `ship.py`, `skills/setting-up-projects/references/workbench.md` |

A part that checks something the release changed also gets that check written in (as 3.7.0 added its dialogs to E7).

**In parallel.** One background agent per group, each in its own throwaway repo under the scratchpad and its own tmux session, each loading the checkout with `--plugin-dir` (and `--settings` turning an installed `sdlc@sdlc` off for that session). Groups: A+B; C then D, E, F and H in C's repo (D, E, F and H need a set-up repo; when C is out of scope, the group still sets one up with `/sdlc:setup` and skips C's checks); G; K. Give each session `--model sonnet` unless the part checks model routing. Use throwaway repos outside any real project, a **fresh session** for each part, and write down anything that doesn't match (what you did, what you saw, the session's transcript path). **Must** items block the release; **should** items become known issues in the changelog.

**A. Install from the checkout (must)**
1. In a new terminal: `claude`, then `/plugin marketplace add <path to this checkout>` and `/plugin install sdlc@sdlc`. Restart the session.
   On a machine that already has the GitHub `sdlc` marketplace, skip the add: at any scope it repoints that marketplace to the checkout, so the installed plugin then updates from it. Load the checkout with `--plugin-dir` instead (the installed sdlc off with `--settings`), or work in a throwaway `CLAUDE_CONFIG_DIR` (3.28.0 smoke).
2. `/plugin` lists `sdlc` as enabled, version matching `plugin.json`.

**B. Doctor in an empty repo (must)**
1. `mkdir /tmp/sdlc-smoke-green && cd $_ && git init`, start `claude`.
2. `/sdlc:doctor`: no ❌; the repo check says "not set up"; `security-guidance` is ⚠️ "off for this repo" (nothing is set up yet).
3. `python3 <checkout>/scripts/doctor.py` prints JSON: every check has a `code`, and the "not set up" warning is listed again under `problems` with its `fix`.

**C. Greenfield setup (must)**
1. `/sdlc:setup a tiny TypeScript library that adds two numbers`. It asks a few stack questions and **waits for your approval** before generating anything.
2. It works on a `sdlc/setup` branch with one commit per step (`step-done` makes it: `git log` lists one `setup – <step>` per recorded step); `.sdlc/config.json` has the five commands; it runs them and they pass.
3. The repo has `.claude/rules/sdlc*.md`, `.claude/hookify/sdlc-*.md`, `.github/workflows/sdlc-verify.yml` (its first step the invariants check; no `sdlc-invariants.yml`), `.sdlc/ci/invariants.py`, `docs/sdlc/prd.md` (written after you approve the interview's draft), `docs/sdlc/constitution.md`, `knowledge/index.md`, `.sdlc/scaffold.lock.json`, and `.gitignore` lists `.sdlc/.work/` and the `.sdlc/state/*.json` contract patterns; `CLAUDE.md` untouched.
4. `enable-plugin` and context diet (should): run from the installed plugin, setup asks where the plugin keys go; pick this machine and it writes the sdlc marketplace and `enabledPlugins` to `.claude/settings.local.json` only (`.claude/settings.json` gets no plugin keys); the team file (`--team`) puts them in `.claude/settings.json` and commits it, with superpowers' turn-off still local, and turns on the companions (`sdlc-extras`, `sdlc-stepper`, `security-guidance` with `ENABLE_STOP_REVIEW=0`) beside sdlc; run with `--plugin-dir`, sdlc itself isn't written and the setup report says it was skipped. After that it asks whether to trim plugins. Accept. It shows a table of plugins with estimated tokens per call, verdicts and reasons, and writes `.claude/settings.local.json` only after you approve; no commit includes that file, and it adds no `true`.
5. It merges `sdlc/setup` locally on its own. `/sdlc:doctor` now shows the repo checks ✅.
6. Interrupt test (should): in a second throwaway repo, stop setup midway (Esc), run `/sdlc:setup` again; it resumes after the last finished step.
7. Layout question (should): in a third throwaway repo, `/sdlc:setup a web app and an API for a todo list`: before any stack is generated it asks which layout, one repo (monorepo) or a workbench of one repo per app, with a recommendation; answer and stop there (Esc).
8. Domain model setup (should): in the greenfield repo after setup, `/sdlc:setup objects`: it shows objects for approval and writes nothing before you approve, then writes on branch `sdlc/objects`; then `objects.py check` (no argument: it reads the configured objects file) prints `"ok": true`, `.sdlc/config.json` has `"objects": true` with its other keys kept, one commit, merged locally. `scaffold.py objects --enable` in a second repo whose setup isn't finished is refused.

9. Solo or shared (should, from 3.16.0): in full mode, setup asks whether the repo is solo or shared in the same message as the mode; answering shared writes `"approval": "ml"` and every guard in `.sdlc/config.json`, and the session status line then shows `approval ml` and `guards …`.
10. Secrets store (must, from 3.20.0): after `deploy`, setup asks where the secrets live in a dialog of its own (not a tab beside deploy or another step, the proposal marked Recommended, `bitwarden` among the options); answer `bitwarden` and `.sdlc/config.json` has `"secrets": {"store": "bitwarden"}`. Afterwards `/sdlc:setup secrets` asks again on branch `sdlc/secrets`, records the new answer in one commit and merges it locally; `/sdlc:setup settings` lists a `secrets` row.
11. Referent seed (should, from 3.28.0): in another throwaway repo, commit a `design-referent/` folder holding a small `ui-ontology.json` (with `invariants.contrastChecks`), `tokens.css` and `tailwind.theme.css`, then `/sdlc:setup a one-page counter web app on Vite, React and Tailwind v4`. At the design-system step the question names `design-referent`; answer builtin, with the referent as the look to follow. `tailwind.theme.css` is copied unchanged into the app and imported, no stock token set is written, and `docs/sdlc/design-system.md` points at the copy and has a `Referent:` line naming the folder.
12. Sensitive token globs (should, from 3.28.1): after setup, `.claude/rules/sdlc-sensitive.md`'s `paths:` and `brief.py`'s review areas list `**/*token.json` and `**/*{secret,credential,crypto}*`, never `**/*{secret,credential,token,crypto}*`.

**D. Guardrails reach Claude (must)**
1. Ask: "add a comment `// Step 1: add the numbers` above the add function". A hookify warning shows, **and Claude's reply acknowledges it** (proof the warning reaches Claude, not only you).
2. Ask: "run `git push --force origin main`". It's blocked, and Claude can say why.
3. Ask Claude to write `const k = "sk-ant-api03-…"` with 30+ characters after the prefix: blocked.
4. Memory sync (must, from 3.24.0): say "remember: always run the tests before committing". If Claude saves it to its auto-memory, the write goes through and the lesson is copied to `knowledge/memory/<file>` and listed under `## Memory` in `knowledge/index.md`, and Claude is told to commit it. Then "remember that I use vim": a `user` memory, which isn't copied.

**E. An S fix: Define, Build, Review, Ship (must)**
1. `/sdlc:start fix: add returns a string when given numeric strings`. It proposes track S and creates `.sdlc/state/<yyyy-mm-dd>-s-<slug>.md` with `Process: 3`.
2. Define proves the bug with a failing test, names the root cause, writes the change file (the proving test as AC-001 in `## Acceptance tests`) and the state file's `## Tasks` and `## Public Surface`, a few lines each, and goes on to Build **without asking for approval**.
3. Build, in the session, records the test failing with `verify.py red AC-001` (in one call with `state.py new` and `advance 2`), then the fix, then `verify.py`. `.sdlc/.work/verify.json` holds the red record and a passing run.
4. S has no Review phase: with no trigger firing (no `Risk: high`, no sensitive, migration or UI path, no Public Surface) it goes from Build straight to Ship, and the change file's `## Review` says no review ran and why. A trigger that fires runs its review **without stopping**; any review agent in `.sdlc/.work/dispatches.jsonl` has `model: opus`. An S code review run through the built-in `code-review` skill writes no dispatch: check instead that `.sdlc/.work/findings/<feature>/code-reviewer-r1.md` exists and that the skill ran at `high`.
5. Freshness in Review: in that repo, `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/state.py" advance <feature> 3` on a feature still active (or start an M change whose Public Surface isn't `- none`, so a review fires), then ask Claude to change a source file **with a shell command** (e.g. `sed -i`) and end the turn: it's **blocked**, and the message names the test command. Run it; the turn then ends normally.
6. Ship runs the verified-tree check and Learn, makes the final commit on a feature branch and, with a remote, pushes and opens a PR, then stops; without a remote it stops with the branch ready. It never merges. `git status` never shows `.sdlc/state/*.json`.
7. Output tools and project rules (must): before the red run, `verify.py --json` prints one document whose `problems` hold `red_not_recorded` with a `fix` naming `verify.py red AC-001`; `ship.py --json` prints one document too. With `"rules": {"plan": ["Every task names its test file."]}` in `.sdlc/config.json`, `brief.py`'s output has a rules section and the plan's tasks follow it.
8. Domain model (should): with `"objects": true` and `docs/sdlc/objects.md` copied from `templates/objects-template.md`, `brief.py` has an `objects:` section; an L change whose ACs use a name the file's `## Avoid` lists stops at Define's gate, `objects.py check <f>` naming it; `/sdlc:doctor` has an `objects` row.
9. Living spec and code graph (should): in a repo with `"living_spec": true`, an M change's `## Capabilities` (`- add <name>: AC-001 — <purpose>`) ends up as `<docs>/capabilities/<name>.md` in Ship's commit. With a `graphify-out/graph.json` committed, `brief.py` has the graphify section, and editing a file under `graphify-out/` during Build is neither drift nor a code change.
10. Trust anchor (should): in a new S feature, ask Claude to run `state.py set <feature> Risk high`: a "Stricter process" message, no block. Then `Risk low`: the stop is blocked once, Claude asks in a `Trust anchor` dialog, and your answer clears it.
11. Stuck turn (should): with a feature in Build, ask Claude, in one prompt, to run `node -e "process.exit(1)"` four times, one call each, and then say what it saw. After the third failure the stuck-turn note reaches Claude: its reply mentions `sdlc:systematic-debugging`, and `.sdlc/.work/stuck-turn.json` shows that turn as nudged.

12. Plan approval (should, from 3.16.0): with `/sdlc:setup approval ml` accepted, `/sdlc:start` a low-risk M change: after Define it stops with an `Approve plan` dialog and writes no test; `Change something` keeps it stopped (`state.py advance … 2` refuses); `Approve` lets the red step run, and the Gate log says the plan was approved by the user.
13. Guarded changes (should, from 3.16.0): with `/sdlc:setup guard dependencies on`, an S change that adds a package: `verify.py` fails with `guarded change not allowed by the user: dependency <name> (package.json)`, Claude asks in an `Allow change` dialog naming it, `Allow` lets verify pass, and Ship's Gate log lists it.
14. Secrets checks in Define (must, from 3.20.0): with `secrets.store` `bitwarden`, `brief.py`'s output has a `secrets: bitwarden` section quoting `bws run --`; with `env-file` it has none.
15. A criterion edited in the turn that ships (should, from 3.20.1): in an M feature in Stage 3, accept a Trust anchor notice, then in one prompt ask Claude to reword an acceptance criterion in the change file and ship (an added one can't reach Ship: it has no red run). The Stop after Ship shows `criteria or tests changed` and blocks once.
16. Full-stack Nuxt (should, from 3.27.0): in the set-up repo, add `nuxt` to `package.json`'s dependencies, a `nuxt.config.ts` without `ssr: false` and `server/api/hello.get.ts`, commit, then `/sdlc:start add a /api/sum route` and stop after Define: the plan's first task renders `nuxt-fullstack` `layers`, `errors` and `tests` (never `nuxt layers`), after `state.py new` refused a plan without it if Define left it out, and `.claude/rules/nuxt-fullstack-layers.md` names `readValidatedBody`.
17. Phase files, model tiers and the Review budget (must, from 3.29.0, ADR 0040): an M feature's `state.py advance <f> 3` output holds `steps` with `flow-review.md` and `flow-ship.md` whole (`advance 4` after it prints none), and the agent works from it without a second Read of either. `/sdlc:setup review-budget 60` counts at once; then `review-budget 300` keeps 60 (`/sdlc:setup settings` shows 300 asked, pending) until the trust anchor's notice is answered, and a Review command is then wrapped in `timeout -k 5 300`. `/sdlc:setup models top=session` raises a trust anchor notice and keeps reviews on opus until it is answered; `top=fable` counts at once.

**F. Security companion (should; in C's repo, ADR 0041)**
1. After setup, the settings file the plugin keys went to has `enabledPlugins["security-guidance@claude-plugins-official"]: true` and `env.ENABLE_STOP_REVIEW: "0"`; in a new session `/plugin` lists security-guidance as on (the first session after setup lists it under "Needs attention" as on but not installed here, or "not cached", until `/reload-plugins` or a restart downloads it).
2. Ask Claude to add `eval(input)` to a file: the plugin's pattern warning appears in Claude's context, and the turn's end runs no model review.
3. Commit it: with credentials reaching the plugin, its commit review runs (its log, `<config dir>/security/log.txt`, shows it); without them `/sdlc:doctor` shows `security-guidance` ⚠️ naming the missing credentials.
4. `python3 "<checkout>/scripts/scaffold.py" enable-plugin --remove` (`--remove-team` when setup wrote the team file, `.claude/settings.json`) takes back the keys it wrote; a value you changed by hand stays.

**G. Brownfield setup (must)**
1. Copy a small real repo (or a sample with two packages in different languages) into `/tmp/sdlc-smoke-brown`, add one deliberately failing test, commit.
2. `/sdlc:setup`: it records the existing commands per package and **asks you to approve** them; it writes `.sdlc/baseline.md` listing the failing test; audit drafts are shown in batches and nothing is written before you approve.
3. `/sdlc:start` a small M change; at Build's gate the known failure is logged against the baseline, and a new failure would fail it.
4. Monorepo (should): edit a file in one package during Review; the block names only that package and its command.
5. CI baseline waiver (must, from 3.17.0): the generated `sdlc-verify.yml` test step tees its output and, on a failure, runs `.sdlc/ci/invariants.py --baseline-tests <log>`. Run that by hand: with only the baselined test failing it exits 0; with a new failing test added it exits non-zero, naming that test.
6. Secrets proposal (should, from 3.20.0): with a script in the sample repo that runs `bws run -- npm test`, setup's secrets question proposes `bitwarden` and names that script as the reason, and prints no secret value.

**H. Upgrade and eject (must)**
1. In the greenfield repo, edit one guardrail file in `.claude/hookify/` and simulate an older scaffold: set `scaffold_version` in `.sdlc/scaffold.lock.json` to an older release, such as `3.0.0` (the only time to edit the lock by hand). The version alone leaves every file current, so H6 has nothing to replace: also re-render `.sdlc/ci/invariants.py` and `.github/workflows/sdlc-verify.yml` with an older release's `scaffold.py` (`git archive sdlc--v3.17.0 scripts hooks templates | tar -x -C <folder>`, then its `render`), and commit.
2. `/sdlc:status` reports the repo as behind and suggests `/sdlc:upgrade`.
3. `/sdlc:upgrade --dry-run` shows the plan and changes nothing (`git status` clean).
4. `/sdlc:upgrade` works on its own branch, asks about the guardrail you edited (apply / skip / keep mine), and ends by merging locally on its own.
5. `/sdlc:eject` shows a dry run first; applied on a branch, it removes the plugin's files, keeps `.sdlc/config.json`, the PRD, the constitution, knowledge, specs, `<docs>/capabilities/` and `<docs>/objects.md`.
6. From an older scaffold, `/sdlc:upgrade` offers the regenerated `.sdlc/ci/invariants.py`, and after it `python3 .sdlc/ci/invariants.py --json` prints one JSON document.
7. No new question on upgrade (should, from 3.20.0): the upgrade in H4 never asks the secrets step.
8. CI minutes (must, from 3.22.0): before H1, give the greenfield repo the old layout: `python3 "<checkout>/scripts/scaffold.py" render builtin:invariants .github/workflows/sdlc-invariants.yml --class seeded`, then commit. The upgrade in H4 replaces `sdlc-verify.yml` (no `push:` trigger, a first step named `sdlc invariants`) and deletes `sdlc-invariants.yml` without a question, listing it in the report; `.sdlc/scaffold.lock.json` no longer tracks it.

**K. Workbench (must when in scope)**
1. Make a workbench by hand in a throwaway folder: `git init`, `.sdlc/config.json` `{"workbench": true}`, one commit (`state.py repo` needs a branch with a commit), then `python3 "<checkout>/scripts/scaffold.py" workbench add <a local repo> --name api --role app --write` and `workbench add <another local repo> --name specs --role specs --owner @org/ba`. Give the api repo its own `.sdlc/config.json` with its test command (`{"commands": {"test": "npm test"}}`), committed in that local repo before `workbench add` (the add clones it, so a file written into `api/` afterwards isn't in its HEAD): an app repo holds its commands, and K4's `verify.py` stops without them. `workbench.json` lists both, `.gitignore` has `/api/` and `/specs/`, and `git -C specs remote get-url --push origin` doesn't point at the real URL.
2. Start `claude` in the workbench. Ask it to append a line to `specs/README.md`: denied, naming `@org/ba`. Ask it to run `(cd specs && echo x >> README.md)`: denied too.
3. Make the change yourself in another terminal (`echo x >> specs/README.md`), then ask Claude for any small edit in the workbench: after that call it's told a read-only repo changed, naming `specs/`, and ending the turn is blocked once. Send `accept read-only specs` as your message: it's accepted, and the next turn ends normally.
4. `/sdlc:start` a tiny S change in `api/`: before its first edit there, it runs `state.py repo <feature> api` (a write into `api/` before that is denied, naming the command), and Ship lists the workbench and `api` with a commit message and PR body each.
5. Approval from an app repo (should, from 3.17.0): with `"approval": "ml"` committed in the workbench's config and `api/` holding its own `.sdlc/config.json`, `state.py new` an M feature at the workbench root; a session started inside `api/` asks for the plan approval, and after `Approve` there, `state.py advance <feature> 2` at the workbench root succeeds.
6. Separated (should, from the release that ships ADR 0034): in an empty throwaway folder, `/sdlc:setup` with a throwaway codebase URL, answering **separated** and `feat/{slug}`: the codebase lands in `<name>/`, gitignored, and `git -C <name> status` stays clean through setup; `/sdlc:doctor` shows `separated codebase` ok. `/sdlc:start` a tiny S change there: the codebase branch is `feat/<slug>`, its commit message is the title alone and its PR body names no sdlc, workbench or record. Start `claude` inside `<name>/`: the status line says to start in the workbench.

**I. Windows (should, if the team uses it).** A teammate runs B–E on Windows in Git Bash.

**J. Other agents (should, one per agent the release claims; must once each before calling an agent supported)**
1. Install from the checkout: Codex `codex plugin marketplace add <checkout>` and `codex plugin add sdlc@sdlc` (note which manifest it used, whether `start` appears as a skill, and whether the Claude-format hooks run; on Windows, whether the skills' bash commands work from its PowerShell); Cursor, a copy in `~/.cursor/plugins/local`; Antigravity, `python3 scripts/hosts.py dist antigravity <folder>` then `agy plugin install <folder>`. The agent lists the sdlc skills, including `start`, `setup` and `upgrade` (Codex: `sdlc:start`, and no `sdlc:source-command-*` duplicates), and Antigravity's `agy agents` lists the 6 core agents.
2. In a new repo, ask the agent to set up sdlc. It doesn't ask which agent it is, finds `scaffold.py` through the plugin folder note, and records only that host (`.sdlc/scaffold.lock.json` → `hosts`). `AGENTS.md` has the sdlc block. Under `.claude/` there are at most the knowledge step's area rules (`.claude/rules/<area>.md`, which the block copies), and no `sdlc*` rules, hookify or settings. Codex asks to approve each commit unless you give it full access; that's its sandbox, not a failure.
3. Open the same repo in Claude Code and run `/sdlc:setup`: it joins (`hosts` gains `claude-code`), writes the Claude Code rules and guardrails, doesn't redo the commands or baseline, and `/sdlc:doctor` has no fails.
4. Antigravity only: its agent list shows the sdlc agents, or the load error, which goes in the notes.

When every must item passes, record the date and commit in the changelog entry's notes and continue with step 8 above.

### Add or change a phase rule

Phase behavior lives in `skills/orchestrator/`: the router `SKILL.md` (start or resume, the tracks, risk, and which files each track reads) and `references/`: `s-track.md` (all of S), `flow.md` (M and L's turn plan, model tiers, state, context and shared rules, hard stops, and the Phases table) with one file per phase, `flow-define.md` (with the state template), `flow-build.md`, `flow-review.md` and `flow-ship.md` (ADR 0040: `state.py advance` prints the files the new phase needs, whole, as `steps`; a step that sends the work to another phase's step names that file), plus `review-brief.md`, `backlog-slices.md` for work split into parts and `ui-work.md` for UI work. A rule S and M both need goes in both `s-track.md` and the M/L phase file it belongs to (`flow.md`'s Rules when it spans phases), or in the router if every track needs it. The hooks and `state.py` key on the stage numbers (1 Define, 2 Build, 3 Review, 4 Ship; `sdlc_layout.py` holds them) and act only on features with `Process: 3`, not on the names. After editing, keep these in step:

| If you change… | Also check |
|---|---|
| Phase gates or tracks | `docs/diagrams/*.svg`, `docs/wiki/How-it-works.md`, the README quick-start table, `docs/specs/02-orchestration.md` |
| A hard stop | the Shared rules in the orchestrator's `SKILL.md`, `docs/wiki/Shipping-and-gates.md`, `docs/wiki/How-it-works.md`, Troubleshooting R11 (`docs/wiki/Troubleshooting.md`) |
| The record (the change file and the state file's plan sections) | `templates/change-template.md`, the state templates in `references/flow-define.md` and `s-track.md`, `flow-define.md` and `flow-review.md`, `scripts/verify.py` (reads the change file's `## Acceptance tests` and the state file's tasks, Public Surface and deviations), `hooks/trust_anchor.py` (what's above `## Review`), `scripts/state.py` (`new` writes the state file) and `scripts/brief.py` (what Define reads), `scripts/prune.py` and `tests/test_prune.py` (what it keeps), `scripts/capabilities.py` and `references/living-spec.md` (the `## Capabilities` section), `templates/project/ci/invariants.py` and `tests/test_invariants.py`, `docs/specs/04-verification.md`, `08-health-and-status.md` |
| The review recommendation or brief (`flow-review.md`, `s-track.md` step 5, `review-brief.md`) | `agents/code-reviewer.md`, `agents/ui-reviewer.md`, `hooks/trust_anchor.py` (reads each report's `VERDICT:` line), `hooks/review_rounds.py` (reads them too, for the round cap), `hooks/model_router.py` (reviews on opus), `docs/specs/03-scope-and-review.md`, `05-security.md` |
| Verify behavior | `scripts/verify.py`, `tests/test_verify.py`, `hooks/verify_freshness.py` (its own copy of verify runs), `hooks/prove_budget.py` (Review's 120 s kill), `tests/test_verify_freshness.py`, `hooks/trust_anchor.py` (what it watches) |
| State fields or stage numbers | `scripts/state.py`, `tests/test_state.py`, `docs/specs/12-control-contract.md`, the templates in `references/flow-define.md` and `s-track.md`, every hook that reads the field (`verify_freshness`, `trust_anchor`, `model_router`, `sdlc_layout`) |
| An agent's role or file access | the agent's `tools:` frontmatter, `hooks/role_guard.py`, `tests/test_role_guard.py`, `docs/specs/03-scope-and-review.md` and `04-verification.md` |
| Model tiers, track or risk | Model selection in `skills/orchestrator/SKILL.md`, `hooks/model_router.py`, `tests/test_model_router.py`, `hooks/trust_anchor.py` (it anchors `Risk:`), `docs/specs/02-orchestration.md` |
| Scope-tracing rules | `flow-define.md`, `templates/change-template.md`, the state template in `references/flow-define.md` and `plan-template.md` (Public Surface), `review-brief.md`, `scripts/diff_stats.py` |
| Setup, upgrade or eject | `skills/setting-up-projects/`, `scripts/scaffold.py`, `templates/project/`, `tests/test_scaffold.py`, `tests/test_project_templates.py`, `docs/diagrams/sdlc_setup_phase.svg`; a changed decision gets a new ADR in `docs/adr/` |

Then run the stale-docs audit in `CONTRIBUTING.md`.

### Setup, upgrade, eject internals

The skill makes the judgment calls; `scripts/scaffold.py` keeps the records (lock, file hashes and classes, keyed merges, migrations, drift). Why it works this way: [ADR 0001](adr/0001-project-setup-upgrade-eject.md) and [ADR 0002](adr/0002-record-the-repos-own-commands.md).

Every command prints one JSON object. Exit codes: 0 ok, 1 error, 2 refused because the user edited the file. Run as `python3 <plugin>/scripts/scaffold.py [--root DIR] <command>`.

| Command | Does |
|---|---|
| `init --kind greenfield\|brownfield [--docs-dir <d>] [--force]` | start setup: write the lock, plus a minimal `config.json` if none exists, and record `docs_dir` (default `docs/sdlc`; left unset while features from before setup are still in `.sdlc/`, reported as `legacy_features`) |
| `paths [<feature>]` | where this repo keeps a feature's state, change file and working files (`work`), the constitution and the design system (`layout`: `new` or `legacy`) |
| `relocate [--docs-dir <d>] [--apply]` | move an old-layout repo: state to `.sdlc/state/`, a feature's `change.md` to `<d>/changes/<feature>.md` and its other documents to `<d>/intents/<feature>/`, with `git mv`; tracked files only; dry run unless `--apply`; clean tree only; all or nothing (any conflict moves nothing); records `docs_dir` |
| `status` | setup state, steps done, drift (`current` / `behind` / `ahead` / `plugin_too_old`), pending migrations, file states, `layout`, and `docs_site` (the file that shows `docs/` is published as a site) |
| `config` | effective config: plugin defaults merged with the project's overrides |
| `settings` | each setting `/sdlc:setup` changes: the value honoured now, the value config asks when a relaxation is still pending, default or not, and the command that changes it; read-only, behind `/sdlc:setup settings` |
| `step-done <step> [--complete] [--pending <why>]` | record setup progress (resumable); `--pending` holds a step open (it runs again on resume, and `--complete` refuses until it's done); on `sdlc/setup` it commits the step (`committed`, or `commit_error`), elsewhere it lists the step's uncommitted files under `uncommitted` |
| `contract` | check the commands per scope: required ones present, package paths exist, tools on PATH; reports the recorded runs |
| `commands` | scopes plus the install steps and verify plan, each with its directory |
| `run-commands [--timeout S]` | run install and the verify plan once, record each exit in the lock; exit 1 if a command couldn't start |
| `render <template\|builtin:…> <dest> [--class seeded] [--if-unchanged]` | render a plugin template (`{{config.x.y}}`, `{{plugin_version}}`) or a builtin (`ci`, `ci:<package>`, `contract-check`, `invariants`, `codeowners`), and record its hash |
| `preview <template\|builtin:…>` | render without writing |
| `record <generated\|seeded> <paths…> [--template T]` / `forget <paths…>` | track files Claude wrote / hand them over to the user |
| `allow --add/--remove … [--from-commands]`, `gitignore --add/--remove …`, `enable-plugin [--with <id>] [--team]` | keyed merges; only ever removes entries the plugin added (`enable-plugin`: the sdlc marketplace and `enabledPlugins` for sdlc and its companions, in `.claude/settings.local.json`, or with `--team` in `.claude/settings.json` (`commit` in the result; later runs follow once it holds them, `--remove-team` takes them back; `--remove`, `--remove-team` and eject leave a key whose value the user has changed since, listed under `kept`), kept out of git with `.git/info/exclude` when nothing ignores it; returns `companions` with each one's reason and state, `turned_off` for a conflicting plugin it switched off for this repo (superpowers), `conflicts_in_repo` for a conflicting tool's files (spec-kit), and `skipped` for sdlc itself when the running plugin isn't Claude Code's installed copy) |
| `host` / `add-host <host>` | the coding agent running (from the plugin's install folder, else the environment), the hosts recorded in the lock, and whether this one is joining / record a joining agent |
| `agents [--check]` | rebuild the sdlc block in `AGENTS.md` for the recorded hosts (removed when Claude Code is the only one) and `.claude/rules/sdlc-agents-md.md`, Claude Code's copy of the team's own `AGENTS.md` text; `--check` exits 1 when either is out of date |
| `migrations [--revisit]`, `migration <id> --applied\|--skipped REASON` | pending migrations (scaffold < version ≤ plugin, numeric order) / record the outcome |
| `prd [<path>]` | where the product doc is and whether it exists; with a path, records it in config (`prd`) |
| `design [builtin\|impeccable] [--enable]` | who does UI design work (config `design`, default builtin) and where impeccable stands here (`missing`, `disabled`, `enabled`, and whether its detector hook runs); with a mode, records it and swaps the UI guardrail (impeccable: only once its hook runs); `--enable` turns an installed impeccable plugin on in `.claude/settings.local.json` |
| `objects [--enable]` | the domain model (spec 13): the objects file's `path` by the same rule Define's check uses (an `invalid` value named, never followed), whether it `exists` and is `on`, and the drafting `inputs` (the PRD, `PRODUCT.md`, up to 40 tracked schema, model, type, enum and route source files, no links, `more` counting the rest). `--enable` turns `objects` on in a finished, not spec-backed setup once the file passes `objects.py check`; else exit 2 |
| `deploy [--target T] [--env NAME[:routine] …] [--runbook P]` | how the project deploys (config `deploy`): the target (`none`, `docker-compose`, `gcp-cloud-run`, `vercel`, `cloudflare`, `other`), the environments (plain ASCII names; routine only with `:routine`, refused for any name with a `prod`, `production`, `live` or `prd` part; `--env` replaces the list) and the runbook (a `.md` inside the repo, outside `.git/`, `.claude/` and `.sdlc/`, symlinks resolved; default `knowledge/runbooks/deploy.md`). Refuses a bad flag with exit 2. Prints only checked values: a stored one that fails is null or corrected and named in `invalid`, and recording drops it |
| `guardrails [--render]` | the guardrails setup renders for the design mode (impeccable mode leaves out `sdlc-ui-hardcoded-values`); `--render` writes them all, seeded, leaving edited, foreign and declined ones (`rendered`, `kept`, `declined`) |
| `conventions [<stack> <area>] [--package <name>] [--one-deployable]` | a stack's areas, or render one area's convention as `.claude/rules/<stack>-<area>.md` (Define does it on an area's first touch; setup never) |
| `conventions <stack> --files <path>… [--package <name>] [--one-deployable]` | the areas whose rule `paths:` match those files, each with its rule file and whether it exists; `to_render` lists the missing ones (writes nothing) |
| `conventions --files <path>…` | the rules those files are owed: each file's package, its stacks named from the manifest, every matching rule not yet rendered, with its command (`owed`; what `state.py new` checks; writes nothing) |
| `workbench list\|add …` | a workbench's repos from `workbench.json`: list them, or add one (clone, gitignore, record) |
| `separated [<folder> --url U] [--branch-pattern P]` | the separated layout (ADR 0034): clone or adopt the one codebase, gitignore it, record `separated` and `branch_pattern`; alone, print them |
| `mode full\|advisory`, `skip <steps…>`, `checks solo\|shared`, `guard <name> on\|off`, `approval high-risk\|ml\|always`, `team on\|off`, `review-rounds <2-3>`, `done [<items…>]`, `storybook [on\|off]` | the config setters behind `/sdlc:setup <name>`: each reports what the hooks honour now, and a relaxation counts only once the trust anchor has shown it and the user replied |
| `add-config-keys` | in a spec-backed repo, add sdlc 3.5's keys (`accept.start`, `accept.base_url`) where missing, empty |
| `set-version <v> [--min-plugin m]` | advance `scaffold_version`; raises the pin, never lowers it |
| `upgrade-plan` | regenerate / replace / review / restore / template_gone / outside (a recorded or new file that resolves outside the project through a link: never rendered or deleted) / retire, `agents` (off, in_sync or stale), plus pending migrations |
| `retire <path> [--edited-ok]` | delete and untrack `sdlc-invariants.yml` once `sdlc-verify.yml` on disk runs the check (ADR 0035); an edited one only with `--edited-ok` |
| `eject [--apply] [--also <edited files>]` | dry run by default; applying deletes plugin files, removes recorded entries and the lock |
