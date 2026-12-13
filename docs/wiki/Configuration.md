# Configuration

Setup writes `.sdlc/config.json`. It's yours to edit, and holds only what differs from the plugin defaults (`templates/project/config.defaults.json`, deep-merged: your values win, lists replace). Most teams only touch it to change a command.

**To see and change settings, type `/sdlc:setup settings`.** It lists every setting below that has a `/sdlc:setup` subcommand, with its value now, whether it is the default, and any change still waiting for your reply to the trust anchor; then it asks which to change and runs that subcommand. `commands`, `packages`, `areas`, `ci` and `rules` are edited by hand.

**After changing `commands` or `ci`, run `/sdlc:upgrade`** so the generated CI follows. Never edit `.sdlc/scaffold.lock.json` by hand.

## Common keys

| Key | Meaning |
|---|---|
| `commands` | `install`, `test`, `lint`, `typecheck`, `build`, as the team runs them. `null` = the step doesn't apply |
| `packages` | Monorepo, instead of `commands`: `[{"name", "path", "stack", "commands"}]`, each run from its path. A root `commands.test` beside it (for example `turbo run test`) runs after every package in verify and CI, and a full run of it counts for every package. Other root commands don't run |
| `areas.*` | Path patterns for policy rules and reviewers: `source`, `ui`, `tests`, `migrations`, `sensitive`, `ci`. **Keep `sensitive` and `migrations` right:** a path they miss gets no security review |
| `review_rounds` | Review rounds before the agent stops and asks you: 2 (default: the review, then one check of its fixes) to 3; 4 to 9, valid before 3.26, count as 3; anything else counts as 2. Setup asks it; `/sdlc:setup review-rounds` changes it. A lower value applies at once and stays for the feature; a higher one applies to features started after it's committed, or at once when you type `/sdlc:setup review-rounds <n>` |
| `review_budget` | Seconds Review lets a command other than the project's own run before the prove-budget hook kills it: 120 (default), 30 to 590. A shorter budget counts at once; a longer one is shown to you by the trust anchor and counts once you reply. `/sdlc:setup review-budget <seconds>`. [ADR 0040](../adr/0040-model-tiers-budget-and-phase-files.md) |
| `models` | Each model tier, `{"top": …, "standard": …}`. `top` runs every review agent and team mode's analyst: `opus` (default), `fable` or `session`. `standard` runs every other subagent (team mode's builder and releaser too): `sonnet` (default), `opus`, `fable` or `session`. `session` dispatches without a model, so the subagent runs on your session's model; as `top` it can put reviews below opus, so it counts only after you accept the trust anchor's notice. A named model is the tier's floor, which the model router enforces; `haiku` is never used. `/sdlc:setup models top=fable standard=session`. [ADR 0040](../adr/0040-model-tiers-budget-and-phase-files.md) |
| `mode` | `full` (default: the whole workflow, its hooks and gates) or `advisory` (the skills and agents as aids; no hook, gate or guardrail, except a workbench's read-only guard). Setup asks it first; `/sdlc:setup mode …` changes it. A move to advisory is shown to you by the trust anchor. [ADR 0030](../adr/0030-modes-and-skips.md) |
| `skip` | Full mode only: steps this repo skips, any of `security-review`, `code-review`, `ui-review`, `pr`. A skipped review doesn't run and `## Review` says so (`security-review` skips only Review's; the security-guidance plugin keeps its own switches); `pr` ends Ship after the local commit. `/sdlc:setup skip …` (or `--clear`); a newly skipped step is shown to you by the trust anchor |
| `guards` | Opt-in guards, each `"<name>": true`. `s_tests`: an S feature's red step locks its test files as on M and L, so a test changed afterwards fails verify until a `test-change` deviation and a red run at Base are recorded. `dependencies`: verify fails on a dependency name new since the feature's Base in a known manifest (a version bump is fine). `lint_config`: verify fails on any change to a known lint or type config file and on an added suppression comment (`@ts-ignore`, `eslint-disable`, `# type: ignore`, `# noqa`, …). You allow an item by answering Allow in the `Allow change` dialog, or typing `allow`; an allowed dependency gets the dependency audit in Review, and Ship writes the allowed items into the record. `ui_evidence`: Ship needs a screenshot in the feature's work folder `ui/` (or a manual reason under `## UI evidence` in the change file) for a change touching `areas.ui`, and lists them in the PR. `/sdlc:setup guard s-tests|dependencies|lint-config|ui-evidence on|off`; turning one off is shown to you by the trust anchor. `/sdlc:setup checks shared` turns on every guard and `approval: ml` at once (setup asks solo or shared); `checks solo` takes them out. [ADR 0032](../adr/0032-opt-in-guards.md) |
| `approval` | Which plans wait for your approval before Build: `high-risk` (default: high-risk M only, as before), `ml` (every M and L; L no longer approves itself) or `always` (S too). Answer the `Approve plan` question with Approve, or type `approve <feature>`; `state.py advance <f> 2` refuses until then, and autopilot blocks the part. `/sdlc:setup approval …`; a move to fewer stops is shown to you by the trust anchor. [ADR 0031](../adr/0031-approval-policy.md) |
| `done` | The project's Definition of Done: 1 to 10 one-line items every change shows before Ship (a changelog line, docs updated…). Setup asks it; `/sdlc:setup done` changes it. Define copies it into the change file's `## Definition of Done`, each item is ticked with its evidence, and `ship.py` refuses while one is open. A change from Base is shown to you by the trust anchor, and for a feature in flight an item leaves the bar only once you accepted that notice |
| `storybook` | `true`: Storybook is the living design system (builtin design mode only; needs a `.storybook/` folder). The stories are the component catalog: each component a change touches gets a story for every state the spec names, and the UI review checks against them. `scaffold.py storybook on\|off` (setup's design step). An optional `commands.storybook` (your Storybook build, e.g. `npx storybook build --test`; the test runner needs a served Storybook) runs in verify right after `build` (in a monorepo, a root one runs after the packages') |
| `team` | `true`: team mode (full mode only). An M or L feature's stages run as role agents the orchestrator coordinates: `analyst` for Define (top tier), `builder` for Build and each fix round (standard tier), the reviewers, `releaser` for Ship (standard tier), each tier as `models` sets it; the role guard holds each to its files. It costs about twice a single session per feature, in tokens and wall time, with no measured quality gain over it so far (2026-12-11 cost and quality audit, five runs per task, p = 0.60 and 0.68). `/sdlc:setup team on\|off` |
| `rules` | Your own lines per document: `{"change": [...], "plan": [...], "review": [...]}`. Define applies `change` and `plan`; every review checks `review` against the diff. Other keys are ignored |
| `ci` | `os` matrix (default `["ubuntu-latest"]`; add `"windows-latest"` for Windows teammates; Swift runs in its own `verify-macos` job). Toolchain versions: `node_version`, `java_version`, `dotnet_version`, `oasdiff_version`. `on_push` (default `false`): also run on pushes to main; on anyway while another workflow starts on verify's run (`workflow_run`). `skip_paths` (default `["**/*.md"]`): a change touching only these runs no verify; the sdlc records always run. Set `[]` before making `sdlc verify` a required check. `sdlc-contract.yml` runs on every pull request whatever `skip_paths` says, and passes at once when the contract is unchanged, so it can be required as it is: a skipped run never reports, and the PR waits ([ADR 0035](../adr/0035-ci-on-pull-requests-only.md)) |
| `secrets` | Set by setup's secrets step (`/sdlc:setup secrets` changes it). `store`: `none`, `env-file`, `bitwarden`, `1password`, `doppler`, `platform`, `other`. A store with a plugin reference (`bitwarden`) gives Define its checks. An invalid value is ignored and reported |
| `deploy` | Set by setup's deploy step (`/sdlc:setup deploy` changes it). `target`: `none`, `docker-compose`, `gcp-cloud-run`, `vercel`, `cloudflare`, `other`. `environments`: `[{"name", "routine"}]`; only a routine one deploys without your go-ahead, and a production one (any name with a `prod`, `production`, `live` or `prd` part) never does. `runbook`: default `knowledge/runbooks/deploy.md`. An invalid value is ignored and reported |

## Optional features

| Key | Meaning |
|---|---|
| `living_spec` | `true`: one file per capability under `<docs_dir>/capabilities/`, merged at Ship ([How it works](How-it-works.md#optional-features)). Not used in a spec-backed repo |
| `objects` | `true` (or an in-repo path): the domain model `<docs_dir>/objects.md`. Set by `/sdlc:setup objects`. Does nothing in a spec-backed repo |
| `design` | `builtin` (default) or `impeccable` ([Setup with impeccable](Project-setup.md#setup-with-impeccable)) |

## Less common

| Key | Meaning |
|---|---|
| `project.kind` | `greenfield` or `brownfield`, set by setup |
| `project.profile`, `project.owners` | Multi-app repos: `lean` or `large`, and for `large` the CODEOWNERS entries (`{pattern: [handles]}`, in order) |
| `workbench` | `true` in a workbench repo (with `workbench.json`). In an app repo: the workbench's repo name (`shop-workbench` or `acme/shop-workbench`), which its CI checks out and which stops features starting there |
| `separated` | A separated workbench's codebase folder (`myproj`): its commands and `packages` are this config's own and run there (a package `path` is relative to it; one whose `..` leads out of it is refused); sdlc writes nothing in it. Set with `scaffold.py separated` ([ADR 0034](../adr/0034-separated-layout.md)) |
| `branch_pattern` | A separated codebase's feature branch: `{feature}` (default, the feature's name) or `{slug}` (without date and track), e.g. `feat/{slug}` |
| `api_contract` | Multi-app repos with the contract check: `{"path", "spec"}` |
| `docs_dir` | Where sdlc documents live (default `docs/sdlc`; use `.sdlc` or another folder if `docs/` is a published site). Without it, a repo uses the old all-in-`.sdlc/` layout |
| `contract.required` | Commands every package must list, `null` allowed (default: all five) |
| `verify.order` | Order of verify steps (default lint, typecheck, build, storybook, test; a custom order must list `storybook` for `commands.storybook` to run) |
| `prd` | The product doc's in-repo path, when setup used an existing PRD as it is (default `<docs_dir>/prd.md`) |
| `baseline` | Baseline location (default `.sdlc/baseline.md`; a blank or non-string value means the default, and doctor warns). Ship, the trust anchor and CI read the file as it was at the feature's `Base:` |
| `accept` | A spec-backed repo's acceptance run: `start` (the command that starts the app) and `base_url` (where the tests reach it); per package too. Doctor warns when unset |
| `spec_lock` | Path to the criteria lock, when it isn't the one `*criteria.lock.json` git tracks |
| `min_plugin_version` | Teammates on an older plugin get a warning |
| `intake.labels` | `/sdlc:intake` collects only GitHub issues carrying one of these labels (default: every open issue) |
| `observe.signals` | Outside services `/sdlc:observe` reads through their MCP servers (Sentry, PostHog, …); off by default |

Why it's designed this way: ADRs [0001](../adr/0001-project-setup-upgrade-eject.md), [0002](../adr/0002-record-the-repos-own-commands.md), [0005](../adr/0005-greenfield-monorepo-layout.md), [0006](../adr/0006-split-sdlc-docs-from-machinery.md), [0007](../adr/0007-multi-tool-adapters.md). `scaffold.py` reference: [runbook](../runbook.md#setup-upgrade-eject-internals).

## Security hook switches

The security hooks are Anthropic's `security-guidance` plugin, which setup turns on beside sdlc ([ADR 0041](https://github.com/tammai/sdlc/blob/main/docs/adr/0041-security-guidance-from-upstream.md)). Its switches are its own (see its README), set in the shell or in the settings file's `env`. Setup writes one: `ENABLE_STOP_REVIEW=0`, so it doesn't review every turn's end; sdlc's Review covers security-touched work. Pattern warnings and the commit and push reviews stay on. `/sdlc:setup` doesn't change the others, and `enable-plugin --remove` takes back only what it wrote.
