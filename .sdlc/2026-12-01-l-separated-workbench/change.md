# Separated setup: a private workbench around one codebase, with nothing from sdlc in the codebase

## Why

**Request (verbatim):** "i want to decouple sdlc files with codebase, codebase has nothing related to sdlc, all sdlc files will be in a separated repo called workbench, both repo in a same parent folder and we run session on that folder. how do you think?"

The developer who uses sdlc works on a codebase their teammates share. The teammates don't use sdlc: its files and commits clutter the history for them, and sdlc's hooks conflict with the teammates' own hooks in the codebase's `.claude/settings.json`. Setup today writes into the codebase (`.sdlc/`, `sdlc-*` rules and guardrails, CI, a lint import, `.gitignore` lines). ADR 0025's workbench keeps feature records out of the app repos, but each app still gets a small sdlc setup, and the workbench covers only greenfield projects with two or more apps.

This change adds a second layout setup offers: **separated**. The workbench repo holds every sdlc file and record, and the codebase sits inside it, gitignored and untouched. Design: [ADR 0034](../../docs/adr/0034-separated-layout.md).

**The user's words:**
- Why: "teamates dont use, conflict with other teamate hooks, and keep history clean too."
- Scope: "just one workbench per codebase (this codebase may be single repo, momo repo or polyglot)".
- Layout: "B nested is fine. this change dont breaking current projects, this structure is just a option to choose when setting up new project. Asking user to separated sdlc or integrated sdlc into codebase".
- Teammates' hooks not loading in sdlc sessions: "skipping is fine". Workbench remote: "private repo". Branch pattern: "yes". The codebase PR: ship.py "still open[s]" it.

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| The codebase sits one folder down inside the workbench (gitignored) and sessions start in the workbench | a plain parent folder with both repos side by side; side by side with `additionalDirectories` | Claude Code loads `.claude/` and the plugin keys only from the session folder and the folders above it; every workbench guard assumes repos one level down (ADR 0034) |
| Config: the workbench's `.sdlc/config.json` holds `"workbench": true`, `"separated": "<folder>"` and optional `"branch_pattern"`; the codebase's `commands`, `packages`, stack and baseline are the workbench config's own keys | a per-repo config file under `.sdlc/repos/<name>.json` | one config, read by every existing reader; the workbench has no product code, so its own commands were empty anyway |
| **The seam: scope paths.** In a separated workbench `sdlc_scopes.scopes` prefixes every scope path with the codebase folder (`.` → `myproj`, `apps/web` → `myproj/apps/web`), as does the root step of `scaffold.verify_plan` | a separate code path in verify, contract, run-commands and the freshness hook | every reader of scopes then runs the codebase's commands in its folder with no change of its own |
| `workbench_scopes` gives the codebase's scopes (from the workbench config) as repo scopes; `verify.repo_failures` skips the codebase (its commands already ran in the main plan) | demanding the codebase's own config | the codebase has none by design |
| `scaffold.py separated <name> --url <url> [--branch-pattern P]`: one command sets `workbench: true`, adds the codebase as the writable app (cloning it, or adopting a git repo already in `<name>/`) and records `separated`; with no name it prints the setting. It refuses a second, different codebase, another writable repo in the manifest, a reserved or bad name, and a pattern that doesn't make a valid branch name | doing it by hand with `workbench add` plus config edits | one call setup can't get half right; repo config is the user's, so the values are checked when read too |
| `branch_pattern` placeholders: `{feature}` (the feature's full name, the default, so branches are named as today) and `{slug}` (the name without its date and track); `state.py repo` applies it to the codebase only; `## Repos` records the branch it made, which every later reader already uses | changing the workbench's own branch | the workbench branch stays the feature's name, which Define's flow and ship rely on |
| Codebase commit message: the subject only, no `Record:` line. Codebase PR body: the title, `## What changed` (the change file's acceptance criteria without their ids) and `## How it was verified` (the verify plan's commands); no mention of sdlc, the workbench, the record or the other PRs. The workbench's own message and PR body are unchanged | stopping after the push | the user asked that ship still opens the codebase PR |
| ship.py refuses, before anything moves, when the codebase's changes (committed since its base, or to stage) include a plugin-owned path: `.sdlc/`, `.claude/rules/sdlc*`, `.claude/hookify/sdlc-*`, `.github/workflows/sdlc-*` | trusting setup alone | the codebase's history is the thing the user wants kept clean, and a stray render could otherwise ship |
| Doctor in a separated workbench: a fail row for a `separated` value that isn't a writable listed repo, a fail row for plugin-owned files in the codebase, and no "app without its own config" warning for it | — | doctor is where drift shows |
| A session started inside the codebase already resolves the workbench as its project (hooks walk up to `.sdlc`), but misses the workbench's `.claude/`; the session status line says to start in the workbench instead | a new hook | the status line is already printed once per session |
| Default area globs that are anchored at the root (`.github/**`, `{infra,…}/**`) gain a codebase-prefixed copy in a separated workbench; the `**/` globs already match inside it | prefixing every glob | only the anchored ones would miss the codebase |
| Setup: a hard stop right after the full-or-advisory question, integrated (default) or separated, with the procedure in `references/separated.md` (SKILL.md is at its size limit: one line there) | a row in greenfield.md and brownfield.md only | it applies to both kinds |

**Proposals not asked for:** None.

## Acceptance criteria

- **AC-001** Given a workbench set up with `scaffold.py init`, when `scaffold.py separated myproj --url <repo>` runs, then config holds `"workbench": true` and `"separated": "myproj"`, `workbench.json` lists `myproj` as the one writable app and `/myproj/` is gitignored; it refuses a second, different codebase, another writable repo, a reserved or bad name, and a `--branch-pattern` with no placeholder or one that doesn't make a valid branch name, with exit 2 or a refusal and nothing written.
- **AC-002** Given a separated workbench (single repo, or with `packages`), when `scaffold.py commands`, `scaffold.py contract` and `verify.py` run, then each command runs in the codebase's folder (`myproj`, `myproj/<package>`), a failing codebase command fails verify, and verify never asks for the codebase's own `.sdlc/config.json`.
- **AC-003** Given a separated workbench with `branch_pattern` `feat/{slug}`, when `state.py repo <f> myproj` runs on the workbench branch `2026-12-01-m-month-filter`, then the codebase gets branch `feat/month-filter` from its default branch and `## Repos` records it; with no pattern the branch is the feature's name, as before.
- **AC-004** Given a separated feature ready to ship, when `ship.py` runs, then the codebase's commit message is the subject alone and its PR body holds the title, the acceptance criteria without their ids and the verify commands, with no `sdlc`, `workbench`, `.sdlc` or record path in either.
- **AC-005** Given a separated feature whose codebase changes include a plugin-owned file (`.sdlc/…`, `.claude/rules/sdlc*.md`, `.claude/hookify/sdlc-*`, `.github/workflows/sdlc-*`), when `ship.py` runs, then it refuses naming the file, and the state file and branches are as they were.
- **AC-006** Given a separated workbench, when doctor runs, then a codebase holding plugin-owned files is a fail naming them, a `separated` value that isn't a writable listed repo is a fail, and the codebase is not reported as an app without its own config.
- **AC-007** Given a session started inside the codebase of a separated workbench, when the SessionStart hook runs, then the status line says to start sessions in the workbench folder, naming it.
- **AC-008** Given a separated workbench, when `scaffold.py config` runs, then each default area glob anchored at the root also appears prefixed with the codebase folder (`myproj/.github/**`), and `**/` globs are unchanged.
- **AC-009** Given the setup skill, then it asks integrated or separated as a hard stop right after the mode question, and `references/separated.md` records the codebase with `scaffold.py separated`, skips every step that would write into the codebase, and states what the codebase never gets.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_separated.py › SeparatedSetup.test_separated_records_the_one_codebase_and_refuses_the_rest | `python3 -m unittest discover -s tests -t tests -p test_separated.py -k test_separated_records_the_one_codebase_and_refuses_the_rest` |
| AC-002 | tests/test_separated.py › SeparatedScopes.test_commands_run_in_the_codebase_folder | `python3 -m unittest discover -s tests -t tests -p test_separated.py -k test_commands_run_in_the_codebase_folder` |
| AC-003 | tests/test_separated.py › SeparatedFeature.test_codebase_branch_follows_the_pattern | `python3 -m unittest discover -s tests -t tests -p test_separated.py -k test_codebase_branch_follows_the_pattern` |
| AC-004 | tests/test_separated.py › SeparatedShip.test_codebase_commit_and_pr_say_nothing_of_sdlc | `python3 -m unittest discover -s tests -t tests -p test_separated.py -k test_codebase_commit_and_pr_say_nothing_of_sdlc` |
| AC-005 | tests/test_separated.py › SeparatedShip.test_ship_refuses_plugin_files_in_the_codebase | `python3 -m unittest discover -s tests -t tests -p test_separated.py -k test_ship_refuses_plugin_files_in_the_codebase` |
| AC-006 | tests/test_separated.py › SeparatedDoctor.test_doctor_reports_plugin_files_and_a_bad_codebase_entry | `python3 -m unittest discover -s tests -t tests -p test_separated.py -k test_doctor_reports_plugin_files_and_a_bad_codebase_entry` |
| AC-007 | tests/test_separated.py › SeparatedSession.test_session_in_the_codebase_points_to_the_workbench | `python3 -m unittest discover -s tests -t tests -p test_separated.py -k test_session_in_the_codebase_points_to_the_workbench` |
| AC-008 | tests/test_separated.py › SeparatedScopes.test_anchored_area_globs_cover_the_codebase | `python3 -m unittest discover -s tests -t tests -p test_separated.py -k test_anchored_area_globs_cover_the_codebase` |
| AC-009 | tests/test_separated.py › SeparatedDocs.test_setup_asks_and_describes_the_separated_layout | `python3 -m unittest discover -s tests -t tests -p test_separated.py -k test_setup_asks_and_describes_the_separated_layout` |

## Must never break

- An integrated repo, and an ADR 0025 workbench without `separated`, behave exactly as before: same scopes, branches, commit messages, PR bodies and doctor rows.
- Repo config and `workbench.json` stay untrusted input: a `separated` or `branch_pattern` value is checked where it is read, and a bad one never becomes a path, a branch or a shell word.
- ship.py's refusals all come before the state file or any branch moves.

## Failure modes

- Untrusted input: `separated` naming `..`, `.sdlc`, a link out of the workbench or a reserved name, and `branch_pattern` producing `--x` or `a..b` → AC-001, AC-006 and the must-never-break line.
- A plugin file rendered into the codebase by mistake (an old command run with `--root myproj`) → AC-005, AC-006.
- Ship interrupted between the codebase commit and the workbench commit: unchanged from ADR 0025 (each repo's commands are listed and can be rerun).

## Out of scope

- More than one codebase in a separated workbench; converting integrated to separated or back; the API contract check; the side-by-side layout (ADR 0034).
- Copying the teammates' hooks into the workbench (the user: skipping is fine).
- Creating the private workbench remote: setup proposes it and creates it only on the user's yes, as for ADR 0025's remotes.

## Review

- **What fired and who chose it:** code (track L, and Public Surface lists `scaffold.py separated`, `separated` and `branch_pattern`) and security (committed config and `workbench.json` values reach branch names, paths, git and the command cwd). Chosen from the trigger list (L, self-chosen).
- **Verdicts:** the reviews ran as general-purpose agents on opus with `agents/code-reviewer.md` and the reviewer brief, because the plugin isn't loaded in its own repo (see Deviations).
  - Code: `.sdlc/.work/findings/2026-12-01-l-separated-workbench/code-reviewer-r1.md` FAIL (CR-01, CR-02, CR-09 high; CR-03 to CR-08), then `code-reviewer-r2.md` PASS.
  - Security: `security-r1.md` FAIL (S-1), then `security-r2.md` PASS.
- **Fixed, with failing tests first** (`tests/test_separated_r1.py`, `tests/test_separated_r2.py`):
  - **A codebase folder that is a link out of the workbench (S-1, CR-09, high).** It could have become the cwd of every command. `separated()` now also runs `repo_dir`. `codebase_problem` is the one check that runs before verify, run-commands, contract and accept run anything, and doctor fails on it. `scaffold.py separated` checks the folder on both paths. A codebase that is listed but not cloned is a `not run:` failure, not a traceback (CR2-02).
  - **A case variant of a listed repo (CR-01, high).** It got a second manifest entry and broke every reader. `workbench add` and `separated` now share `check_new_entry` and `_add_repo`, which compare names case-insensitively (CR-14 too). A listed codebase is cloned back when it's missing, and a different `--url` is refused (CR-06).
  - **The UI-evidence guard blocked every backend change (CR-02, high).** It no longer reads the codebase's own config, which by design doesn't exist.
  - **Ship's plugin-file check.**
    - It counts only what the codebase will hold: additions and changes, unfiltered. Deleting a stale plugin file ships, and a committed `.sdlc/.work/` file is refused (CR-03).
    - It matches plugin paths at any depth (S-3).
  - **The freshness hook.**
    - It looks up the codebase in `## Repos` by its repo name and takes its tree at the codebase top.
    - The codebase's root test covers its packages, and a codebase file outside every package belongs to them (CR-04).
    - At Stop, it names each package's changes once and keeps only its own (CR2-01).
  - **Codebase roots.** The root `accept.start` and a monorepo's root contract steps run in the codebase (CR-05, CR-07), and doctor checks the codebase's commands in the workbench (CR-08).
  - **Trust anchor (CR-10).** It shows an edit of `separated` (with `workbench`) or `branch_pattern`, once set. The watched text of a workbench without them is unchanged.
  - **Branch clashes (CR-11, confirmed by its test).** `state.py repo` refuses to adopt a codebase branch with commits beyond the base: another feature with the same `{slug}`.
  - **Docs (CR-12, CR-13, CR2-03).** `separated.md` now gives the greenfield order (init before `$S separated`), advisory with separated, and setting the real remote later. `SKILL.md` keeps "Keys the user already set stay theirs."
  - **Fixed in passing:** the duplicate import in `repo_failures`, the path-prefix check in `neutral_body`, and the duplicate entry check in `cmd_separated`.
- **Tickets** (in `.sdlc/todo.md`):
  - A `packages[].path` with `..` leads out of the codebase, as it does out of an integrated repo (S-2).
  - Doctor looks for plugin files only at the codebase's top level; ship refuses them at any depth (security r2).
  - A failed clone on a listed codebase leaves its `.gitignore` line (CR2-04).
- **Drift and manual checks:**
  - Every drift is in `## Deviations`: the new helpers, the freshness hook and the trust anchor, and the round tests.
  - Two AC-002 assertions were corrected and the test re-run red at Base, with the whole test lock re-red at Base.
  - No AC is manual.
  - Full suite on Python 3.10: 1126 tests OK.
- **Lessons filed:**
  - A recurring defect: "A new layout routes around a check the old path made", in `.sdlc/recurring-defects.md`.
  - The decision itself is ADR 0034.
