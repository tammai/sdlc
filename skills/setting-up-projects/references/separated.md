`${CLAUDE_PLUGIN_ROOT}` is the sdlc plugin's folder. Claude Code fills it in; on other agents it stays as written, so use the installed plugin's folder instead: the one above this file that holds `scripts/` and `skills/`.

# Integrated or separated

Decision: `${CLAUDE_PLUGIN_ROOT}/docs/adr/0034-separated-layout.md`. Asked right after the full-or-advisory question, on greenfield and brownfield alike, with the question tool, in a call of its own (hard stop; never a tab beside the mode, team or checks questions). It is not the multi-app workbench of `workbench.md` (one repo per app): don't word an option as one.

- **Integrated** (default, recommended when the team uses sdlc): sdlc's files go in this repo, as the rest of `SKILL.md` describes.
- **Separated** (recommended when teammates don't use sdlc, their hooks would clash with sdlc's, or the history must stay free of sdlc): every sdlc file and record goes in a private `<project>-workbench` repo, and the codebase sits inside it, gitignored. The codebase may be one repo, a monorepo or polyglot; one codebase per workbench.

Name the answer in the `detect` step's commit. Integrated: carry on with `SKILL.md`. Separated: the rest of this file, then `SKILL.md` from `detect` on, with the changes below.

**Advisory and separated** go together: `detect` below runs as written, then advisory's short step list (`advisory.md`) runs in the workbench. The codebase gets nothing either way.

```
<project>-workbench/          private git repo; every session starts here
  .sdlc/  .claude/  knowledge/  AGENTS.md  workbench.json  .gitignore (/<codebase>/)
  <codebase>/                 the team's repo: untouched, nothing of sdlc in it
```

## Where the session is

- **Started in an empty folder, or one that is already the workbench:** that folder is the workbench. Ask for the codebase's clone URL (or the path of a checkout to move in) in the same question as the branch pattern (below).
- **Started inside the codebase:** setup can't move the session. Say so, propose `<parent>/<project>-workbench/` with the codebase cloned (or moved) into it, and stop: the user restarts the session in the workbench and runs `/sdlc:setup` there. Write nothing in the codebase.

The workbench's remote is a **private** repo of the user's. Ask it in the same question as the codebase URL and the branch pattern: propose a name and offer to create it now (`gh repo create <name> --private`), later, or never; creating it is outward-facing, so only on the user's yes. No remote yet is fine: setup's commits stay local.

## `detect`

1. The workbench folder is a git repo (`git init -b main` if not) with a clean tree; branch `sdlc/setup` as usual.
2. `$S init --kind <greenfield|brownfield>`: the kind is the codebase's (no source files in it: greenfield).
3. **Branch pattern** (asked with the codebase URL above): how the codebase's feature branches are named. Propose one from its recent branches (`git ls-remote --heads <url>`, or `git -C <codebase> branch -r` once cloned): `feat/{slug}`, `feature/{slug}`, … `{feature}` is the feature's full name (`2026-12-01-m-month-filter`, the default), `{slug}` the name without date and track (`month-filter`).
4. Greenfield, where no codebase exists yet: `mkdir <codebase> && git -C <codebase> init -b main` first (the generator runs in it in step 5), and `--url` is the remote it will have (its own path, `./<codebase>`, until it has one; once the remote exists, set its `url` in `workbench.json` and commit that, since `$S separated` refuses a different `--url`). Then, either kind, `$S separated <codebase> --url <url> [--branch-pattern <pattern>]`: sets `"workbench": true`, clones the codebase into `<codebase>/` (or adopts the git repo already there), lists it in `workbench.json` as the one writable app, gitignores it and records `separated`. It refuses a second codebase, another writable repo, a name that differs only in case from a listed one, and a folder that is a link. Run again on a fresh clone of the workbench, `$S separated <codebase>` clones it back. Alone, `$S separated` prints the setting.
5. Then `greenfield.md` or `brownfield.md`, run against the codebase from the workbench:
   - **Commands** go in the workbench's own `.sdlc/config.json` (`commands`, or `packages[]` with paths relative to the codebase, never leading out of it with `..`), and run in `<codebase>/` (`$S commands` shows each `cwd`). `$S contract` and `$S run-commands` check them there.
   - **Baseline** and the **audit's** drafts go in the workbench (`.sdlc/baseline.md`, `knowledge/`).
   - Greenfield's generator runs inside `<codebase>/` (that's product code, not sdlc's).
   - **Skipped, recorded with the reason "separated: the codebase gets nothing from sdlc":** `ci` (no `sdlc-verify.yml` in the codebase; its own CI stays), the AI-config migration (the codebase's `CLAUDE.md` stays as it is and still loads when Claude reads files there).

## Common steps

Every step writes in the workbench, never in the codebase:

| Step | In a separated workbench |
|---|---|
| `rules` | as written; `$S config` already adds codebase-prefixed copies of the root-anchored area globs (`<codebase>/.github/**`); a project-specific glob you add is workbench-relative (`<codebase>/src/auth/**`) |
| `guardrails` | as written, into the workbench's `.claude/hookify/` |
| `lint` | skipped: it edits the codebase's `eslint.config.*` or `pyproject.toml`. Record it with the reason |
| `allowlist` | as written (the commands run in the codebase folder) |
| `enable-plugin` | recommend the team file: the workbench is the user's private repo, so its committed `.claude/settings.json` follows them to another machine |
| `gitignore` | as written, in the workbench's `.gitignore` |
| `agents`, `prd`, `constitution`, `design-system`, `knowledge`, `deploy`, `secrets`, `done`, `review-rounds`, `finalize` | as written, in the workbench |

Never run `$S --root <codebase> …`, `/sdlc:setup` inside the codebase, or write `.sdlc/`, `.claude/`, `AGENTS.md`, `CLAUDE.md`, `.github/workflows/sdlc-*` or `.gitignore` lines there. Before `finalize`, `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py"` must show the `separated codebase` row ok.

## What the codebase never gets

No sdlc file, hook, rule, CI workflow, lint import, `.gitignore` line or commit wording. Features still branch it (named by the pattern), commit there with the change's title as the whole message, and `ship.py` opens its PR with a body of the title, what changed and the verify commands, with nothing of sdlc or the workbench. `ship.py` refuses a feature whose codebase changes include a plugin file. The workbench's own branch, commit and PR carry the record.

## Working in it (for the report)

- Every session starts in the workbench. A session started in the codebase finds the workbench's `.sdlc/` but not its `.claude/`; its status line says to start in the workbench.
- The codebase's own `.claude/settings.json` (the teammates' hooks and permissions) doesn't load in sdlc sessions: that's what keeps them from clashing.
- A feature runs as in a workbench (`workbench.md`, Working in a workbench): `state.py repo <f> <codebase>` branches it before the first change there, `verify.py` runs its commands in its folder, `ship.py` lists the workbench then the codebase.
- Claude Code adds its own `Co-Authored-By` line to the commits it makes, in the codebase too; that's Claude Code's commit attribution setting, not sdlc's, and the user turns it off there if teammates shouldn't see it.
- To stop using sdlc: move `<codebase>/` out and delete the workbench.

Report: the workbench's folder and remote, the codebase's folder and remote, the branch pattern, the skipped steps, and that sessions start in the workbench.
