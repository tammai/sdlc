# Advisory mode and skipped steps

Setup's first question: **full** (the whole workflow with its hooks and gates) or **advisory** (the skills and agents as aids, with no gate or process rule; the safety guards against destructive commands and leaked secrets stay on, and free-drive holds a commit of code until its tests passed), for a team whose own workflow would conflict, or a user who drives the session themselves. `mode free-drive` is the same mode. Recommend full unless the user names such a workflow. Decision: `docs/adr/0030-modes-and-skips.md`.

## Team mode (full mode)

In full mode, ask in the same message whether role agents run each M or L feature's stages (team mode: an analyst for Define, a builder for Build, the reviewers, a releaser for Ship, with this session as their coordinator), saying what it costs: about twice a single session's tokens and time per feature, with no measured quality gain over it so far (2026-12-11 audit, five runs per task). Recommend off unless the user wants each stage in a fresh context. Yes → `$S team on` after `init` (it is refused before); `/sdlc:setup team on|off` changes it later.

## Solo or shared checks (full mode)

In full mode, ask in the same message whether the repo is **solo** (the plugin's defaults: only a high-risk M stops for the plan) or **shared** with a team (every M and L waits for the user's plan approval, S locks its tests, verify waits for the user's allow on a new dependency, a changed lint config or an added suppression, and Ship needs screenshots of a UI change). Recommend solo for one maintainer, shared when others commit to the repo. Shared → `$S checks shared` after `init`; solo needs nothing. `/sdlc:setup checks solo|shared` changes it later; a move to fewer checks is shown by the trust anchor. This is how many checks run, not the monorepo's lean/large `project.profile` (`monorepo.md`), which sizes the layout. In a monorepo greenfield setup, ask both in the same message as two questions, and infer neither from the other. A solo developer is usually `lean` and solo; a small team, `lean` and shared; separate roles, `large` and shared. Decision: `docs/adr/0031-approval-policy.md`, `docs/adr/0032-opt-in-guards.md`.

## Advisory setup

After `detect`, run `$S mode advisory`. Then run only these steps:
- `gitignore`
- `allowlist`
- `enable-plugin`
- `context-diet`, with its question
- `knowledge`

For Claude Code, also render `templates/project/advisory/sdlc.md` to `.claude/rules/sdlc.md`.

Record every other step done with "advisory". That means no guardrails, lint, CI, workflow rules, `agents` block, constitution, PRD, design system, deploy or review rounds, unless the user asks for one. `$S guardrails --render` renders nothing in an advisory repo.

## Changing it later

- `/sdlc:setup mode full|advisory` (or `free-drive`, the same mode) runs `$S mode …`.
- A full project can skip named steps: `/sdlc:setup skip security-review|code-review|ui-review|pr` runs `$S skip …`, and `--clear` undoes it.
- Advisory in a set-up repo silences the guardrails already installed, except the five safety guards (`sdlc-dangerous-rm`, `sdlc-force-push-main`, `sdlc-secret-values`, `sdlc-secret-values-bash`, `sdlc-destructive-data`) and the work-loss guard (ADR 0049) (CI's own checks still run in CI), but doesn't remove their files; `$S mode` switches `.claude/rules/sdlc.md` to the advisory note and back while it is unedited. Say so; `/sdlc:eject` removes them.
- Either change toward fewer checks is shown to the user by the trust anchor at the turn's end, and their reply accepts it.
