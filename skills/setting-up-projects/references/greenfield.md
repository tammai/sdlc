# Greenfield setup

The repo has no source code yet. Goal: a minimal skeleton whose commands all pass on day one, so verify.py and CI have real commands from the first feature.

## `stack` – interview, then propose (hard stop)

Ask only what you can't infer, a few questions at a time, with a suggested answer each:

- What is being built: library, CLI, API service, web app, mobile app, several of these?
- For a product with an API (a web app, mobile app or API service), what decides the shape and the backend language: does anything outside this product call the API (partner integrations, other teams' systems, a public API; suggest "no, only its own apps"); the heaviest workload the backend runs (mostly CRUD, background jobs, CPU-heavy, realtime; suggest CRUD); the scale the first year plans for (internal tool, small product, medium product, high load; suggest internal); and a web app, mobile app or backend language the user already wants (suggest none: the table decides).
- Two or more apps (named, or a standalone API with clients from `stacks.md`'s table) → ask which layout, both on offer: one repo holding every app (`monorepo.md`, ADR 0005) or one repo per app inside a workbench repo (`workbench.md`, ADR 0025). Recommend the monorepo when one team owns every app and ships them together; the workbench when apps have separate owners or release cycles, or the project reads other teams' repos (specs, tests, designs). Then follow the chosen file for the `stack`, `skeleton`, `commands` and `ci` steps instead of the sections below.
- Runtime and language per part; package manager; test runner. Apply `stacks.md`'s **Choosing a stack** table to those answers, then propose each stack from its section (pieces, generator, five commands); a stack it doesn't list takes the ecosystem's current mainstream choice, with why in one line.
- Where it deploys (only if it changes the skeleton, e.g. a Dockerfile).

Propose: each pick from the table with its reason and every warning that applies, the stack per package, the directory layout, the generator command for each package, and the five commands per package (below). Keep it to what the first feature needs; no auth, DB, Docker, or infra "for later" unless the user named it. No convention is rendered here either: the stack's conventions (`.claude/rules/<stack>-<area>.md`) are written by the first feature that touches each area, in its Define. **The user approves before anything is generated.**

## `skeleton` – generate with the official tools

Use the ecosystem's own generator (`pnpm create vite`, `npx create-next-app`, `uv init`, `cargo new`, `go mod init`, `dart create`, `flutter create`, `dotnet new`, `gradle init`, …) rather than hand-writing project files. Then apply only what the first feature needs: the test runner and one passing smoke test per package, plus strict type checking where the stack has it. Everything else the product would carry is a choice the user makes in the proposal, listed there as separate items, off unless they say yes: a lint/format tool and its plugins (eslint, `globals`, prettier, …), toolchain pinning (`packageManager`, `engines`, `.python-version`, …), and manifest fields such as `bin` or `exports` that the request doesn't need. A command for a tool the user declined is `null`.

**An existing package is not greenfield.** If the folder already has a manifest (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, …), don't run a generator over it and don't add fields, dependencies or tooling to it: record the commands it already has (as in `brownfield.md`), and ask before adding anything, naming each addition.

## `commands`

Write the project's own commands into `.sdlc/config.json` (only what differs from the defaults goes there):

```json
"project": {"kind": "greenfield", "stack": ["typescript"]},
"commands": {"install": "pnpm install --frozen-lockfile", "test": "pnpm test", "lint": "pnpm lint",
             "typecheck": "pnpm exec tsc --noEmit", "build": "pnpm build"}
```

Use the commands the generated project already defines (`package.json` scripts, `pyproject` tool config, `cargo`, `go`, …); add a script to the project rather than a long inline command. A step that doesn't exist for the stack is `null` (e.g. `"build": null` for a Python app, `"typecheck": null` for shell scripts).

**Acceptance keys**, only in a spec-backed repo (it holds an rspec `criteria.lock.json`, or `.sdlc/config.json` names one as `spec_lock`, or it has `acceptance/manifest.json`), proposed with the commands and approved with them (per package, or top level without packages): `accept.start`, the command that starts the build locally, and `accept.base_url`, the URL the recorded acceptance tests reach it at (`ACCEPT_BASE_URL`). `$S add-config-keys` adds them, empty, where missing. Any other repo gets no such keys.

Monorepo or several stacks: `packages` instead of `commands`, one entry per package with `name`, `path`, `stack` and its own five commands, each run from its `path`. A workspace tool's root-level test command (`pnpm -r test`, `turbo run test`) can go in root `commands.test`: it runs from the root in the verify plan and CI, after every package's own steps, and counts as a full run for every package.

Check: `$S contract` → `ok: true` and `tools_ok: true`. Then `$S run-commands` (install first, then the verify plan, each in its `cwd`, every exit recorded in the lock); every command must have run and exited 0. Fix the skeleton, not the command, if they don't.

## `ci`

`$S render builtin:ci .github/workflows/sdlc-verify.yml --class seeded` generates the workflow from the commands: one toolchain setup per stack, then install and the verify steps per package (with `working-directory`), on an OS matrix from `ci.os` (Swift packages run in their own `verify-macos` job on `macos-latest`, where Xcode is, whatever `ci.os` says). Windows contributors → set `"ci": {"os": ["ubuntu-latest", "windows-latest"]}` in `.sdlc/config.json` first. A stack without a known setup action gets a `# TODO` line in the workflow: fill it in and tell the user. Next to it, `$S render templates/project/ci/invariants.py .sdlc/ci/invariants.py --class seeded`: the workflow's first step runs it on every pull request, checking the shared sdlc files (test reports, the baseline, specs) whichever agent or person changed them. To spend few runner minutes ([ADR 0035](../../../docs/adr/0035-ci-on-pull-requests-only.md)) the workflow runs on pull requests and by hand, not on pushes to main (`"ci": {"on_push": true}` adds them; so does another workflow that starts on verify's run), and skips a change that touches only `ci.skip_paths` (default `**/*.md`, never the sdlc records). A required check that a skipped run never reports blocks the PR: if the user makes `sdlc verify` required, set `"ci": {"skip_paths": []}` first.

## `knowledge` – scaling roadmap

Every greenfield layout (one app, monorepo, workbench) with an approved stack gets `knowledge/decisions/scaling-roadmap.md`, written from `${CLAUDE_PLUGIN_ROOT}/templates/knowledge/scaling-roadmap.md` in the `knowledge` step: copy into its table the candidate rows whose "when" fits the approved shape and stacks, delete the candidates comment, set `updated`, and add `- [decisions/scaling-roadmap.md](decisions/scaling-roadmap.md) — growth steps and their triggers; a met trigger sizes a change L` under `## Decisions` in `knowledge/index.md`. The `deploy` step adds the hosting rows once a target is chosen. User-owned from then on; the constitution's principles point to it (`sdlc:project-constitution`, `references/stack-principles.md`).

Then continue with the common steps in `SKILL.md`. Greenfield has no baseline: every command passes, so there are no known failures.
