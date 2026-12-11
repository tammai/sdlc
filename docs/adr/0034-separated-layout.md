# ADR 0034: A codebase can keep sdlc out entirely: a separated workbench around one codebase

- **Status:** Accepted, 2026-12-01. Record: `.sdlc/2026-12-01-l-separated-workbench/change.md`. Extends [ADR 0025](0025-workbench-for-multi-app-projects.md): reuses its workbench,
  without its per-app sdlc setup.
- **Deciders:** Tâm Mai.

## Context

Setup writes sdlc into the codebase: `.sdlc/`, `.claude/rules/sdlc*`, hookify guardrails, an allowlist, a CI workflow,
a lint import, `.gitignore` lines and feature records. That is right when the team uses sdlc. It is wrong when one
developer does and the teammates don't:

- teammates see files and commits they never asked for;
- sdlc's hooks and the teammates' own hooks in `.claude/settings.json` run in the same sessions and conflict;
- the history carries sdlc records and wording.

ADR 0025's workbench already keeps feature records out of the app repos, but each app still gets a small sdlc setup
(config, lock, CI, guardrails), and it covers only greenfield projects with two or more apps.

## Decision

1. **Setup asks where sdlc's files go**, a hard stop right after the full-or-advisory question, on greenfield and
   brownfield alike: **integrated** (the default, today's layout) or **separated**. Projects already set up are
   unaffected: nothing changes without the new config key.
2. **Separated = a `<project>-workbench` repo around exactly one codebase.** The codebase can be a single repo, a monorepo
   or polyglot. It sits one folder down, gitignored, and is listed in `workbench.json` as the one writable repo. Every
   session starts in the workbench. `scaffold.py separated <folder> --url <url> [--branch-pattern P]` records
   `"workbench": true` and `"separated": "<folder>"` in one call, cloning the codebase or adopting the git repo
   already in `<folder>/`.
3. **The codebase gets nothing from sdlc.** Setup skips everything it would write there: per-repo `init`, `ci`,
   `lint`, `guardrails`, `allowlist`, `gitignore`. Brownfield's audit and baseline read the code and write into the
   workbench. `ship.py` refuses to stage any plugin-owned path (`.sdlc/`, `sdlc-*` under `.claude/`,
   `.github/workflows/sdlc-*`) in the codebase.
4. **The codebase's sdlc config is the workbench's own:** `commands`, `packages[]` (paths relative to the codebase),
   the stack and the baseline. Every scope path gets the codebase folder in front (`.` → `myproj`, `apps/web` →
   `myproj/apps/web`), so verify, the contract check, run-commands and the freshness hook run its commands there
   with no code of their own. Area globs are workbench-relative: the defaults' `**/` globs already match inside
   the codebase, and each root-anchored one (`.github/**`) gains a prefixed copy (`myproj/.github/**`).
5. **The codebase's history reads like any teammate's.**
   - Feature branches follow a pattern recorded at setup (`branch_pattern`: `{feature}`, the feature's name and the
     default, or `{slug}`, the name without date and track, e.g. `feat/{slug}`), checked like any branch name.
   - Commit messages carry no `Record:` line.
   - `ship.py` still pushes and opens the codebase's PR, with a neutral body: the title, the change's acceptance
     criteria without their ids, and the verify plan's commands, with no sdlc, workbench or record links.
   - The workbench keeps its own branch and PR as in ADR 0025.
6. **The workbench is a private repo of the developer's.** Setup recommends one and creates the remote only on the
   user's yes (outward-facing).
7. **The codebase's own `.claude/settings.json` doesn't load**, because the session starts in the workbench. The
   teammates' hooks and permissions don't run in sdlc sessions, which is accepted: it is what removes the conflict.
   The codebase's `CLAUDE.md` still loads when Claude reads files there.
8. **Eject is deleting the workbench** after moving the codebase folder out.

### Alternatives considered

| Option | Why not |
|---|---|
| Session in a plain parent folder, workbench and codebase side by side | Claude Code loads `CLAUDE.md`, `.claude/` and the plugin keys from the session folder and the folders above it, not from siblings. The parent isn't versioned, and hooks get it as `CLAUDE_PROJECT_DIR`. ADR 0025 rejected it for the same reason. |
| Side by side, session in the workbench, codebase via `additionalDirectories: ["../x"]` | Works, but every guard, `target_repo`, doctor and `workbench clone` assume repos one level down; `../` paths widen what a guard must parse. Possible later if keeping the checkout in place matters. |
| ADR 0025's per-app sdlc setup | That setup is itself the footprint this decision removes. |
| sdlc files inside the codebase, hidden with `.git/info/exclude` | History stays clean, but the teammates' hooks still load beside sdlc's, and the records are neither versioned nor backed up. |

## Consequences

- **Good:** teammates see nothing of sdlc, not even in commits or PRs. No hook conflicts. Records are versioned in a
  private repo. Eject is trivial.
- **Costs:**
  - No sdlc CI in the codebase: verification is local, plus the team's own CI.
  - The teammates' hooks, such as a format or secrets hook, don't protect sdlc sessions.
  - Every session must start in the workbench. One started in the codebase finds the workbench's `.sdlc/` (hooks
    walk up to it) but not its `.claude/`; the session status line says to start in the workbench, naming it.
- **Not covered:**
  - more than one codebase in a separated workbench;
  - converting an integrated setup to separated or back;
  - the API contract check;
  - the side-by-side layout.
