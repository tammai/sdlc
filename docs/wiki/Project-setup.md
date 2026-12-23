# Project setup

`/sdlc:setup` prepares a repo once, before the first feature. `/sdlc:start` offers it if the repo isn't set up. Step-by-step plays: [Setup and upgrade](Setup-and-upgrade.md).

```mermaid
flowchart TD
    S["/sdlc:setup"] --> BR["Branch sdlc/setup<br/>(one commit per step, resumable)"]
    BR --> MD{"Who drives?"}
    MD -->|advisory| AD["Free-drive: no flow or questions; safety guards, a failure-mode nudge and a commit gate"]
    MD -->|full| K
    K{"Source code?"}
    K -->|no| G["Greenfield: stack interview, proposal, you approve, generate skeleton"]
    K -->|yes| BF["Brownfield: record commands, baseline, audit, migrate AI configs"]
    G --> C["Common steps: rules, guardrails, CI, PRD, constitution,<br/>design system, knowledge, deploy, secrets, review rounds,<br/>Definition of Done"]
    BF --> C
    C --> M["Merge locally, no push"]
```

![Setup phase in detail](../diagrams/sdlc_setup_phase.svg)

Setup asks first who drives, in plain words: someone who describes what they want and doesn't read code (the **guided** profile: setup then asks nothing technical, takes each recommended option and lists them once at the end; [ADR 0050](../adr/0050-the-guided-profile.md)), a developer who wants the full workflow, or a developer who drives by hand. The answer settles whether the repo runs sdlc in **full** mode (the four phases with hooks, gates and guardrails) or **advisory** mode (the skills and agents as aids, for a repo whose own workflow would conflict; the guards that hold in every mode (destructive commands, secret values, secrets files read or committed) stay on, with free-drive's commit gate: [ADR 0047](../adr/0047-free-drive-is-what-advisory-mode-is.md)). `/sdlc:setup mode full|advisory` changes it later, and a full repo can skip named steps with `/sdlc:setup skip` ([ADR 0030](../adr/0030-modes-and-skips.md)). In full mode it also asks whether the repo is **solo** or **shared**: shared makes every M and L plan wait for your approval and turns on the opt-in guards (an S test lock, new dependencies and lint config, UI evidence); `/sdlc:setup checks solo|shared` changes it later ([ADR 0031](../adr/0031-approval-policy.md), [ADR 0032](../adr/0032-opt-in-guards.md)).

## Principles

- **Your commands, not ours.** Setup records the repo's own `install`, `test`, `lint`, `typecheck` and `build` commands in `.sdlc/config.json`, exactly as the team runs them (`pnpm test`, `go test ./...`, `make lint`). A missing step is `null`. Nothing in the plugin is stack-specific. A monorepo lists `packages`, each with its own path, stack and commands.
- **No tooling you didn't ask for.** Setup never changes your manifest or dependencies: no new fields (`bin`, `engines`, `packageManager`, scripts), no new linter, formatter or devDependency, and no install without asking.

## Greenfield, brownfield, multi-app

| Mode | What setup does |
|---|---|
| **Greenfield** (no source) | Short stack interview, then a proposal you approve. Starts from preferred stacks (Nuxt, Vue, React, Next.js, Flutter, native iOS/Android, Node + Hono, Go + Gin, Python + FastAPI; `skills/setting-up-projects/references/stacks.md`). Three extra answers pick the shape: does anything outside call the API, the heaviest workload, and first-year scale ([ADR 0026](../adr/0026-stack-blueprints-in-setup.md)). The ecosystem's own generator builds the skeleton, a test runner and one passing smoke test. A linter and toolchain pinning are opt-in. Stack rules (`.claude/rules/<stack>-<area>.md`) are written later, by the first feature that touches each area |
| **Brownfield** (existing code) | Shows the detected commands before writing them. Records a **baseline** of what already fails. Explorer agents draft an audit (conventions, git-history gotchas, decisions, area rules), and each batch is written only after you approve it. Existing AI configs (CLAUDE.md, AGENTS.md, Cursor rules, ADRs) are migrated into the [three knowledge tiers](Where-things-live.md#three-tier-knowledge), one diff per source |
| **Two or more apps** (greenfield) | Setup asks which layout. See below |

### Monorepo or workbench

```mermaid
flowchart LR
    Q{"Two or more apps"} -->|"one team, ships together"| MR["Monorepo<br/>apps/&lt;name&gt;/, packages/, docs/"]
    Q -->|"separate owners or release cycles,<br/>or reads other teams' repos"| WB["Workbench<br/>&lt;project&gt;-workbench repo + one repo per app"]
```

| | Monorepo ([ADR 0005](../adr/0005-greenfield-monorepo-layout.md)) | Workbench ([ADR 0025](../adr/0025-workbench-for-multi-app-projects.md)) |
|---|---|---|
| Holds | Every app in one repo | `workbench.json`, the API contract (`contract/v1/openapi.yaml`), shared docs, and **all feature records**. Each app is its own repo cloned inside (gitignored), with its own commands, CI and guardrails |
| Other teams' repos | n/a | Cloned **read-only**: sdlc denies writes and names the owner |
| A feature | One branch, one PR | One branch and PR per repo touched. `ship.py` lists them in merge order (workbench → provider → consumers), and `ship.py <feature> --status` warns about out-of-order merges |
| CI | Per app if roles differ | A consumer's CI checks out the workbench branch named like its PR's (else `main`). A private workbench needs a `WORKBENCH_TOKEN` secret |
| Change later | n/a | `scaffold.py workbench add <url>` / `remove <name>` |

Existing monorepos keep their layout.

### Integrated or separated

Setup's second question (after who drives) is where sdlc's files go ([ADR 0034](../adr/0034-separated-layout.md)):

- **Integrated** (default): in your repo, as everything above describes.
- **Separated**: in a private `<project>-workbench` repo of your own, with the codebase (one repo, a monorepo or polyglot) cloned inside it and gitignored. Pick it when teammates don't use sdlc, when their hooks would clash with sdlc's, or to keep the history free of sdlc.

```
myproj-workbench/          private repo; every session starts here
  .sdlc/  .claude/  knowledge/  workbench.json
  myproj/                  the team's repo, untouched
```

The codebase gets no sdlc file, hook, rule, CI or lint import. `scaffold.py separated myproj --url <url> [--branch-pattern feat/{slug}]` records it. Its commands live in the workbench's config and run in `myproj/`. A feature branches the codebase under your pattern (`{feature}`, the default, or `{slug}`), commits there with the title alone, and `ship.py` opens its PR with a body of what changed and how it was verified, with nothing about sdlc. It refuses a codebase change that holds a plugin file at any depth, and doctor reports one by the same rule. The codebase's own `.claude/settings.json` (your teammates' hooks) doesn't load in these sessions. Procedure: `skills/setting-up-projects/references/separated.md`.

## Common steps (both modes)

| Step | Notes |
|---|---|
| Policy rules, hookify guardrails | `.claude/rules/sdlc*.md`, `.claude/hookify/sdlc-*.md` |
| Lint snippets | Only for a linter the project already has |
| Permission allowlist | For the project's commands |
| Turn plugins on | Asks where: `.claude/settings.local.json` (this machine only) or `.claude/settings.json` (committed, teammates get it; [cloud sessions](Cloud-sessions.md) don't). Companions `sdlc-extras`, `sdlc-stepper` and Anthropic's `security-guidance` are on by default; Anthropic's `design@knowledge-work-plugins` is offered for projects with UI. It names the optional `security-audit` skill with its install command but never runs it. Conflicting plugins (such as superpowers) are turned off for this repo only, with a warning; spec-kit files are reported, and removal is asked |
| Context diet | With your approval ([13](Rules-and-context.md#13-keep-always-loaded-context-small)) |
| CI workflow | Generated from the recorded commands. Asks first if CI already exists |
| `AGENTS.md` block | When Codex, Cursor or Antigravity uses the repo |
| PRD | Your existing one, or drafted from an interview or the code. Guesses are marked "inferred, confirm". You approve before it's written to `docs/sdlc/prd.md` |
| Constitution | The default Simplicity principle plus architecture principles for your stack |
| Design system | UI projects only ([with impeccable](#setup-with-impeccable)). In builtin mode it can make Storybook the living design system instead (`storybook` in [Configuration](Configuration.md)) |
| Knowledge folder | Greenfield: includes a scaling roadmap (growth steps and the trigger for each) |
| Deploy | Asks for the target (for example GCP Cloud Run) and each environment, routine or not. Seeds `knowledge/runbooks/deploy.md` |
| Secrets | Asks where the project's secrets live (`bitwarden`, `1password`, `doppler`, the deploy target's own store, a `.env` file…), stored as `secrets.store`. With Bitwarden, Define shows its checks on every change. Nothing is installed and no command is rewritten. Asked after deploy, in a dialog of its own. `/sdlc:setup secrets` changes it, in one commit on its own branch, merged locally |
| Review rounds | Asks how many review rounds (2 to 3) run before you're asked; stored as `review_rounds` |
| Definition of Done | Asks for the team's own bar beyond tests and review (a changelog line, docs updated…), up to 10 items, stored as `done`; every change ticks each with its evidence before Ship. `/sdlc:setup done` changes it |

The steps that write `.claude/` run only under Claude Code.

To see every setting these steps recorded and change one later, type `/sdlc:setup settings` ([Configuration](Configuration.md)).

## Who owns which file

Everything the plugin places is tracked in `.sdlc/scaffold.lock.json`. The class decides what an upgrade may do:

| Class | Examples | On upgrade |
|---|---|---|
| **Generated** | `.claude/rules/sdlc*.md` | Regenerated |
| **Seeded** | `.claude/hookify/sdlc-*.md`, `.github/workflows/sdlc-verify.yml`, `sdlc-invariants.yml` (only beside CI sdlc didn't generate), `.sdlc/ci/invariants.py`, `.sdlc/lint/*` | Replaced only if unedited. Edited: you choose merge, skip, or keep yours for good |
| **Keyed merge** | Allowlist and plugin keys in `.claude/settings*.json`, `.gitignore` lines, the `<!-- sdlc:begin -->` block in `AGENTS.md` | Only the plugin's own entries; your surrounding text is never touched |
| **Yours** | Commands in `.sdlc/config.json`, `CLAUDE.md`, PRD, constitution, design system, `knowledge/`, baseline, your rules | Changed only by migrations you approve |

**Rule of thumb:** files named `sdlc-*` belong to the plugin; everything else is yours.

**Upgrades.** When the plugin is newer than the scaffold, `/sdlc:start` and `/sdlc:status` suggest `/sdlc:upgrade`. It never blocks your work. See [16](Setup-and-upgrade.md#16-upgrade-after-a-plugin-update). `/sdlc:eject` removes what the plugin owns and keeps your work.

## Setup with impeccable

A UI project can hand design work to the [impeccable](https://github.com/pbakaus/impeccable) skill, while sdlc keeps the record, the gates and the review verdict ([ADR 0021](../adr/0021-impeccable-for-ui-design.md)). The choice is made in setup's `design-system` step and stored as `"design": "builtin" | "impeccable"` (no key means builtin).

```mermaid
flowchart TD
    P["PRD approved"] --> R{"Recommend a mode<br/>(you always choose)"}
    R -->|"user-facing, no design system yet"| I["impeccable"]
    R -->|"internal tool on a stock library,<br/>a design team's system, or offline"| B["builtin"]
    I --> ST{"impeccable here?"}
    ST -->|missing| MI["Prints install command, records builtin.<br/>Rerun: /sdlc:setup design"]
    ST -->|disabled| DI["Asks to enable for this repo.<br/>Restart, then /sdlc:setup resumes"]
    ST -->|enabled| EN["/impeccable init, reads PRD, writes PRODUCT.md<br/>Existing styles: /impeccable document writes DESIGN.md<br/>design-system.md becomes a pointer to DESIGN.md"]
    EN --> GR["Removes sdlc-ui-hardcoded-values guardrail<br/>(impeccable's detector does that job)"]
```

The recommendation also notes impeccable.style's network call and the telemetry opt-outs. sdlc never installs impeccable for you.

| File | Owner | Holds |
|---|---|---|
| `docs/sdlc/prd.md` | you | Product source of truth (wins over PRODUCT.md) |
| `PRODUCT.md` | impeccable | Design-relevant part, linking back to the PRD |
| `DESIGN.md` | impeccable | The design system, once a visual world exists (a system you must stay on is documented as pinned) |
| `docs/sdlc/design-system.md` | you | Pointer to `DESIGN.md` |

**Each UI change in impeccable mode:**

| Phase | What happens |
|---|---|
| Define | `/impeccable shape`; you confirm the brief, which is copied into `## UI mapping` and the ACs |
| Build | Built through impeccable; its detector hook reports after UI edits |
| Review | `ui-reviewer` (opus) runs impeccable's `detect`, applies its `audit` checks as evidence, and writes the verdict. A missing `DESIGN.md` is Medium, not High |

**Starting from a live site.** If the repo holds a design measured from a live site, setup offers it as the system in either mode. That can be a [Refract](https://github.com/tammai/refract) output folder, or another extractor's output with `ui-ontology.json` or `tokens.dtcg.json`. Its token file is wired in as the project's tokens, instead of a stock set. In impeccable mode its `DESIGN.md` and `.impeccable/design.json` become the system without `/impeccable document`, and a different `DESIGN.md` already at the root is never overwritten. `design-system.md` names the folder on a `Referent:` line, and the UI review cites its measured contrast, touch targets and hover/focus states as evidence ([ADR 0039](../adr/0039-referent-seeded-design-system.md)).

If impeccable is missing or turned off when a step runs, the step says so and runs builtin, and `/sdlc:doctor` warns. To switch modes later, run `/sdlc:setup design`. Switching adds or removes the UI guardrail.
