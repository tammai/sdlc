# sdlc

[![Release](https://img.shields.io/github/v/release/tammai/sdlc?display_name=release&label=release)](https://github.com/tammai/sdlc/releases/latest)
[![CI](https://github.com/tammai/sdlc/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/tammai/sdlc/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-D97757)](#install)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)](#install)

![sdlc, a Claude Code harness for your SDLC: install commands, then the four phases Define (spec first), Build (tests red, then green), Review (reviewers picked from the diff) and Ship + Learn (PR open, CI green, knowledge base updated)](docs/assets/cover.svg)

**sdlc is a Claude Code plugin that gives your AI coding agent a software development lifecycle.** On its own, a coding agent writes code fast but plans, tests and reviews only when you ask. sdlc makes that the default on every change: spec-driven development, test-first (TDD) proof, code and security reviews picked from the diff, and an open pull request at the end.

You describe the work; sdlc sizes it and asks you only at the decisions that matter. Merging stays your call.

## What you get

- **Work sized to fit.** A small fix runs straight through. A feature or a project gets a written plan first, and you approve it when the work is high-risk.
- **Four phases.** Define → Build → Review → Ship + Learn, the same on every change (a repo can skip named review or PR steps, or run sdlc in advisory mode, which is free-drive: no flow and no questions, but the safety guards stay on and a code commit waits until the tests were seen passing: [ADR 0030](docs/adr/0030-modes-and-skips.md), [ADR 0047](docs/adr/0047-free-drive-is-what-advisory-mode-is.md)).
- **Spec-driven Define.** It analyzes the request and the code, writes the spec with acceptance criteria and what is out of scope, writes a test case for every criterion, then plans the implementation tasks.
- **Test-first proof.** Each acceptance criterion has a test that fails before the code is written and passes after.
- **Reviews picked from the diff.** Security, code, UI or none, depending on what the change touched.
- **A record of every change.** Each change commits one file that says why it was made and how it was checked.
- **A knowledge base that keeps up.** Before each ship, Learn distills what the change taught into the project's knowledge, so the next change starts from it.
- **Guardrails.** Hooks warn or block in real time on secrets, focused tests and force-pushes to main, and a secrets guard keeps `grep -r`, `rg -uu`, `find -exec cat` or `cat .env` from printing a local `.env` or `.dev.vars` into the chat (best effort). Five safety guards run from install, before any setup and in every mode ([ADR 0046](docs/adr/0046-guards-from-install-in-every-mode.md)); one of them asks before a command that destroys data, such as dropping a database or deleting cloud resources ([ADR 0048](docs/adr/0048-a-rule-can-ask-and-destroying-data-asks.md)).
- **Any stack, any repo shape.** Setup uses the commands your repo already runs, per package in a monorepo or per app repo in a workbench (one repo per app, an option beside the monorepo for new multi-app projects), and generates CI from them. Or keep sdlc out of the codebase entirely: a private workbench around it holds every sdlc file (separated setup).

## See it run

One request, from `/sdlc:start` to an open pull request (22 seconds):

https://github.com/user-attachments/assets/c82013f0-b7f1-44a0-85d2-9407dfa36334

## Install

```
/plugin marketplace add tammai/sdlc#dist
/plugin install sdlc@sdlc
```

Restart the session so the commands and hooks load. `#dist` is the branch with only the files the plugin runs on, rebuilt at each release (about a third of the repo's files); `tammai/sdlc` alone installs the whole repo, tests and docs included.

Optional companions from the same marketplace (`/sdlc:setup` offers them):

- `sdlc-extras@sdlc`: the Ralph loop, hookify commands and extra review agents.
- `sdlc-stepper@sdlc`: a bar above the prompt showing which phase the active feature is in ([README](plugins/sdlc-stepper/README.md)).

For projects with UI, setup also offers Anthropic's `design@knowledge-work-plugins` (off by default): Define uses it for UX copy and Review for an accessibility audit when it's on.

**Requirements:** `git`, `gh`, Python 3.9+. Node is needed only for the brainstorm visual companion. Your project needs nothing extra.

**Shared contracts and spec-backed mode:** sdlc reads major version 1 of the contracts it shares with rspec, bug-hunter and product-rebuild (criteria lock, acceptance bundle, findings), vendored byte-identical in `scripts/contracts/v1/`. They apply only in a repo that holds an rspec `criteria.lock.json` or an `acceptance/manifest.json` (spec-backed mode, for product-rebuild); any other repo works as in 3.4.0.

**Other coding agents (experimental):**

| Agent | Install |
|---|---|
| Codex | `codex plugin marketplace add tammai/sdlc`, then `codex plugin add sdlc@sdlc` |
| Cursor | Customize → Import from Repo with `https://github.com/tammai/sdlc` |
| Antigravity | `python3 scripts/hosts.py dist antigravity <folder>` in a clone, then `agy plugin install <folder>` |

## Quick start

```
/sdlc:doctor                                     # 1. check the install
/sdlc:setup                                      # 2. set up the repo, once
/sdlc:start add CSV export to the reports page   # 3. start a piece of work
```

- **Setup** runs on its own branch. In an existing repo it records your test, lint and build commands. In an empty repo, add a line saying what you're building, for example `/sdlc:setup a REST API for invoices`, and it creates a skeleton for you.
- **Start** sizes the work and runs it through the four phases:

| Size | When | You decide |
|---|---|---|
| **S** fix | 1–2 files, clear expected behaviour | merge |
| **M** feature | a few files, approach mostly clear | at high risk: the plan and which reviews run; merge |
| **L** project | several parts, or an approach still unclear | the plan and reviews only if its own checks leave a doubt; merge |

The agent stops at the open PR with CI green (or after the local commit, when the repo skips the PR step). Merging, production deploys and database migrations are always your call.

Run `/sdlc:start` with no argument in a new session to resume where you left off.

## Commands

| Command | Does |
|---|---|
| `/sdlc:setup` | Set the repo up once (`/sdlc:setup settings` shows every setting and changes one, `/sdlc:setup design` changes the design mode later, `/sdlc:setup deploy` how it deploys, `/sdlc:setup secrets` where its secrets live, `/sdlc:setup objects` turns on the domain model, `/sdlc:setup review-rounds` how many review rounds run before you decide, `/sdlc:setup review-budget` how long Review lets a command run, `/sdlc:setup models` which model each tier runs on, `/sdlc:setup mode` full or advisory, `/sdlc:setup profile` guided (for someone who doesn't read code) or standard, `/sdlc:setup skip` the review or PR steps this repo skips, `/sdlc:setup done` its Definition of Done, `/sdlc:setup team on|off` team mode, `/sdlc:setup checks solo|shared` how many checks a team gets, `/sdlc:setup approval` which plans wait for your approval, `/sdlc:setup guard` the opt-in guards) |
| `/sdlc:start [request]` | Start work, or resume the active feature (`Q-<n>`: an approved queue item) |
| `/sdlc:intake` | Collect waiting work (issues, todos, code-health and observe findings) into a queue you approve item by item (opt-in) |
| `/sdlc:observe [feature]` | After a merge, check the feature against its record and queue what it finds; reads and reports only |
| `/sdlc:status` | Where each feature stands |
| `/sdlc:doctor` | Health check, with a fix for each problem |
| `/sdlc:code-health [path …]` | Audit the whole codebase for what diff reviews never see (duplicated logic, slow data access, redundant tests, CI waste, dead code, stale rules and docs), and propose ranked fixes |
| `/sdlc:upgrade` | Bring the repo up to the installed plugin version |
| `/sdlc:deploy` | Deploy a shipped feature, with your go-ahead |
| `/sdlc:review-pr`, `/sdlc:code-review` | Review a local diff, or a GitHub PR |
| `/sdlc:commit`, `/sdlc:commit-push-pr` | Commit, or commit, push and open a PR |
| `/sdlc:prune` | Delete finished, merged features' working files and keep their record |
| `/sdlc:context-diet` | Trim what Claude Code loads into every call here, after you approve |
| `/sdlc:knowledge-audit` | Check CLAUDE.md, `.claude/rules` and `knowledge/` against the 3-tier budget and propose moves |
| `/sdlc:revise-claude-md` | File this session's learnings into the right knowledge tier |
| `/sdlc:clean-gone` | Delete local branches whose remote branch is gone, and their worktrees |
| `/sdlc:eject` | Remove sdlc's files from the repo and keep your work |

**Update:** update the plugin from `/plugin`, restart, then run `/sdlc:upgrade` in each repo.
**Uninstall:** run `/sdlc:eject` in each repo, then `/plugin uninstall sdlc`.

## Learn more

- [Wiki](https://github.com/tammai/sdlc/wiki): the full docs
- [How it works](https://github.com/tammai/sdlc/wiki/How-it-works): tracks, phases, reviews
- [Playbook](https://github.com/tammai/sdlc/wiki/Playbook): what to do when…
- [Troubleshooting](https://github.com/tammai/sdlc/wiki/Troubleshooting): health checks and fixes
- [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)

## License

MIT, © 2026 Tâm Mai, see [LICENSE](LICENSE). sdlc adapts work from [Superpowers](https://github.com/obra/superpowers), [GitHub Spec Kit](https://github.com/github/spec-kit) and [Anthropic's Claude Code plugins](https://github.com/anthropics/claude-plugins-official). For what came from each one, see [NOTICE.md](NOTICE.md).
