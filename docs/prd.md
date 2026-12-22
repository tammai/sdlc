# PRD: sdlc, a Claude Code plugin for the whole software lifecycle

- **Status:** describes the plugin as it is (the version in `.claude-plugin/plugin.json` plus the "Unreleased" section of the [changelog](../CHANGELOG.md)). Not a wish list; gaps are listed as such.
- **Owner:** Tâm Mai
- **Specs:** [docs/specs/](specs/README.md) · **Decisions:** [docs/adr/](adr/README.md)

## 1. Problem

AI coding agents are fast but unreliable in predictable ways. They skip specs and jump to code; they claim tests pass without running them, or on stale results; they add scope nobody asked for (abstractions with one implementation, options, dependencies, long narrating comments); their review is done by the same context that wrote the code; and what they learn in one session is lost, or piled into an ever-growing `CLAUDE.md` that costs every future session.

Teams that try to fix this assemble several plugins and conventions by hand, each with its own namespace, assumptions and gaps, and nothing ties them into one flow with gates. And process has a price in agent time, tokens and the user's attention.

## 2. Users

| User | Needs |
|---|---|
| **Developer using an AI coding agent** (primary; solo or in a team) | Take a request from idea to merged code with the right amount of process, decide at the moments that matter, and trust that "tests pass" is true |
| **A person who doesn't program** (in scope since 2026-12-22, built after the expert's free-drive profile; [draft spec](specs/drafts/profiles-guided-and-free-drive.md)) | Build and change a product by describing it, with no technical question to answer, and be told in plain words what was tested and what wasn't |
| **Tech lead / AI-driven-development lead** | Roll out one consistent workflow to a team: shared guardrails and conventions, versioned upgrades, no per-person setup |
| **Teammates joining a set-up repo**, in the same or another agent | Install one plugin and get the repo's commands, rules and knowledge without re-explaining |
| **The executing agent** (the session, or with team mode role agents per stage, held by the role guard; later a runner or control app) | Clear phase instructions, the right skill or agent at each step, what the next step needs on file, machine feedback (hooks) when it drifts, and machine-readable state |

## 3. Goals

1. **One install, whole lifecycle:** four phases (Define, Build, Review, Ship with Learn) plus on-request `/sdlc:deploy`, with no other plugin needed.
2. **Process sized to the work:** S, M or L, the smallest that fits. Sized by footprint, not risk words: a change confined to 1–2 files is S unless it's risky, and is never split into parts. Work with several distinct parts that won't fit one session runs as a backlog of parts, optionally unattended (autopilot, in the session or one headless session per part).
3. **The same record at every size:** before any code, Define writes the change file for people (why, and what must be true, each criterion with its test) and the state file's plan sections for the agent (how: tasks, files, Public Surface); Review adds the change file's `## Review`. S writes them in a few lines each. Both files are kept for good.
4. **Few human decisions:** on high-risk M (and on L when its own checks leave a doubt), one approval of the change file and the plan before the build and the choice of reviews after it; added scope, a reviewer and the builder disagreeing on a high finding, CI still red after one fix, merge, production deploy, migrations, anything irreversible. S has no stop before the build. The agent asks a question only when what, why or how isn't clear, one at a time.
5. **Truthful verification:** Build proves each acceptance criterion with `verify.py` (its test recorded failing before its code, passing now), and a bug is proven with a failing test before its fix. After the build the agent recommends reviews (security; code, at one full depth; UI whenever the diff touches `areas.ui`; the advisor where there is one; or none); S runs a fixed trigger list (none unless high risk, a sensitive, migration or UI path, or a declared public surface), M and L choose. Each chosen review runs once, fresh: the code review's round 1 on S and M is Claude Code's built-in `/code-review` where it exists, every other review (later code review rounds included) on `opus`; high findings and bugs go back to Build, each fixed test first across its whole class, and one closing check of the fixes fails only on a high; at the round cap the user can also cut scope. Nothing merges unless the suite is green locally and on CI; no stale test results, and old failures don't block new work.
6. **Scope discipline:** every addition traced from request to diff; over-engineering and unrequested behaviour caught while writing and at review.
7. **Learning that sticks and stays small:** Learn on every feature adds fixed defects to `recurring-defects.md`, which Define and every reviewer read; knowledge in three loading tiers.
8. **Process that costs little more than the plain run:** in time and tokens against plain Claude on the same task, at most 1.2x on S, 3x on M (4x in time) and 2x on L, against plain Claude with a review step added, with hidden-test results held level (M's bar was 1.5x until 2026-10-29: plain plus review finishes an M in about a minute, and writing M's change file, state file and red tests alone takes about that long, so the record has a fixed cost no trimming removes; its time bar went to 4x the same day, after four rounds of cuts held M at 3.9–4.1x: Define about 1.6 min, Build 0.9, Review 1.1, Ship 0.4). The builder works like plain Claude, with no review agents during the build; the cheap model tier is `sonnet` (`haiku` only for an Explore lookup, ADR 0042), and the advisor runs only when it is a chosen review (§8).
9. **The best code first, then time and tokens** ([ADR 0044](adr/0044-quality-first-failure-modes-and-one-closing-reviewer.md), 2026-12-22; until then: results held level with plain Claude): a step stays when a measurement shows it improves the code, or holds it at lower cost. The measure is a blind judge that reproduces defects in each arm's solution, since hidden tests passed in every arm ([benchmark](audits/2026-12-22-quality-benchmark.md)); the cost bars of §8 still apply.
10. **Safe adoption in any supported agent:** setup for new and existing repos (polyglot monorepos too, workbenches of one repo per app, and a separated workbench that keeps sdlc out of a shared codebase) in Claude Code, Codex, Cursor or Antigravity; upgrades that never overwrite the team's edits; clean removal.
11. **Machine-readable state:** one call per state change, and a control contract a runner or control app can follow.

## 4. Non-goals

- Replacing the project's build, test or deploy tooling: sdlc runs the commands the repo already has.
- Bundling outside services (GitHub MCP, Linear, Sentry, Vercel, Playwright, …); phases point to them.
- Deep vulnerability scanning (Anthropic's `claude-security` is not bundled for licensing reasons).
- Operating production: no automatic deploy or rollback; deploy is on request only, and observe (spec 14) reads signals only.
- Generating CI for systems other than GitHub Actions.
- Telemetry or usage metrics.
- Claude Code on Windows without Git Bash.

## 5. Capabilities

| # | Capability | Spec | Commands / entry points |
|---|---|---|---|
| 01 | Project setup, upgrade, eject; commands per package; generated CI | [01-setup-upgrade-eject](specs/01-setup-upgrade-eject.md) | `/sdlc:setup` (`/sdlc:setup settings` to see and change settings), `/sdlc:upgrade`, `/sdlc:eject` |
| 02 | Orchestrated lifecycle: tracks, four phases with the same record at every size, intent before code, how the build runs (inline, parts or parallel), hard stops, backlog parts, autopilot, trust anchor, resume, on-request deploy | [02-orchestration](specs/02-orchestration.md) | `/sdlc:start`, `/sdlc:status`, `/sdlc:deploy`, `scripts/backlog.py`, `scripts/autopilot.py`, `hooks/model_router.py`, `hooks/trust_anchor.py` |
| 03 | Scope tracing, the review recommendation and review facts | [03-scope-and-review](specs/03-scope-and-review.md) | Define, Review; `/sdlc:review-pr`, `/sdlc:code-review`, `scripts/diff_stats.py` |
| 04 | Verification: `verify.py` in Build (each criterion's test from the change file recorded red, the verify plan, drift against the state file's plan), reused in Review; Review's 120 s command limit (a hook), freshness hook, baseline; green locally and on CI before merge; the black-box QA tester on request | [04-verification](specs/04-verification.md) | Build, Review, `hooks/verify_freshness.py` |
| 05 | Security: pattern warnings and a model review of every commit and push from Anthropic's security-guidance plugin, which setup turns on (ADR 0041), secret values blocked by hookify rules and `.env` files kept out of chat by the secrets guard, and the security review in Review on a security-touched change | [05-security](specs/05-security.md) | the security-guidance companion, hookify secret rules, the secrets guard, Review |
| 06 | Guardrails and conventions: policy rules, hookify, lint snippets | [06-guardrails-and-conventions](specs/06-guardrails-and-conventions.md) | `/sdlc:hookify`, setup (`sdlc-extras`: `hookify-list`, `-configure`, `-help`) |
| 07 | Three-tier knowledge; Learn on every feature, recurring defects | [07-knowledge](specs/07-knowledge.md) | `/sdlc:revise-claude-md`, `/sdlc:knowledge-audit`, Define (reads), Learn in Ship (writes) |
| 08 | Health check, code health, status, cleanup and context diet | [08-health-and-status](specs/08-health-and-status.md) | `/sdlc:doctor`, `/sdlc:code-health`, `/sdlc:status`, `/sdlc:prune`, `/sdlc:context-diet` |
| 09 | Autonomous loop for one well-specified task | [09-autonomous-loop](specs/09-autonomous-loop.md) | `/sdlc-extras:ralph-loop`, `/sdlc-extras:cancel-ralph` (the optional `sdlc-extras` plugin) |
| 10 | UI follows the project's design system, without AI slop; or the design work goes to impeccable | [10-ui-design-system](specs/10-ui-design-system.md) | setup, the UI review after the build (`ui-reviewer`), `/sdlc:review-pr ui` |
| 11 | Runs in Claude Code, Codex, Cursor and Antigravity; a second agent joins a set-up repo | [11-multi-agent](specs/11-multi-agent.md) | setup (detects the agent), `scripts/scaffold.py host`/`add-host`/`agents`, `scripts/hosts.py`, `hosts/` |
| 12 | State changes in one call; control contract v2 (`state.json` with `phase`, `events.jsonl`) | [12-control-contract](specs/12-control-contract.md) | `scripts/state.py` |
| 13 | The domain model: one file of the product's objects, names, states and rules that Define and reviews read | [13-domain-model](specs/13-domain-model.md) | `/sdlc:setup objects`, `scripts/objects.py`, `<docs>/objects.md` |
| 14 | The closed loop (opt-in): a queue the owner approves item by item, an unattended start per item, observe after merge | [14-closed-loop](specs/14-closed-loop.md) | `/sdlc:intake`, `/sdlc:start Q-<n>`, `scripts/autopilot.py --queue`, `/sdlc:observe`, `scripts/intake.py`, `scripts/observe.py` |

## 6. Key journeys

1. **Adopt in an existing repo:** install → `/sdlc:doctor` → `/sdlc:setup` (commands recorded, baseline, audit approved in batches, PR) → `/sdlc:start` a small fix.
2. **New project:** `/sdlc:setup <what you're building>` → approve the stack → skeleton, commands and CI pass on day one → first feature.
3. **Feature (M):** `/sdlc:start <request>` → questions one at a time, only where what, why or how isn't clear → the change file and the plan, the change file read and approved once → Build, each criterion's test recorded red, `verify.py` at the end → Review: the agent recommends reviews, the user picks, each runs once and high findings are fixed in Build test first → Ship: Learn, commit, push, PR, CI watched (one fix, then ask) → stop at the PR; merge on the user's word.
4. **Fix (S):** the bug proven with a failing test, then its root cause → the change file and the plan in a few lines each, no stop → test-first fix, `verify.py` → the reviews a fixed trigger list names (none by default) run without stopping → Ship: Learn, PR, CI → stop at the PR.
5. **Bigger than one session:** the change file, the plan and `backlog.md` approved once → parts built and committed in turn, each resumable after `/clear` (or under autopilot) → one Review over the whole branch → one Ship, stopping at the PR.
6. **Plugin update:** `/sdlc:status` shows drift → `/sdlc:upgrade --dry-run` → `/sdlc:upgrade` on a branch → PR.
7. **Something feels off:** `/sdlc:doctor` → [Troubleshooting](wiki/Troubleshooting.md) procedure.

## 7. Requirements across capabilities

| ID | Requirement |
|---|---|
| PRD-1 | Everything a core phase needs ships in one plugin under the `sdlc:` namespace. Niche parts (the Ralph loop, hookify's list, configure and help commands, five extra agents: comment-analyzer, type-design-analyzer, code-simplifier, conversation-analyzer and feature-reviewer) are in the optional `sdlc-extras` plugin, which no core phase needs. |
| PRD-2 | Hooks and scripts are Python 3.9+ standard library only, and never fail the user's session on their own error. |
| PRD-3 | The plugin never merges a feature, deploys to production, runs migrations or installs tools without the user's explicit go-ahead. It pushes a feature branch and opens a PR only at the end of Ship. Setup, upgrade and eject are the exception: each merges its own branch locally at the end, never pushed. |
| PRD-4 | Files the plugin writes into a project are tracked by ownership class; a user's edits are never overwritten without asking. |
| PRD-5 | Vendored material keeps its license and attribution (`NOTICE.md`, `licenses/`). |
| PRD-6 | Always-loaded context stays small: phase text is read only when that phase starts (the orchestrator core, `skills/orchestrator/SKILL.md`, is about 2,200 words and kept under the 20,000-character limit a test checks), each job has one entry point (duplicates are reference files), and `CLAUDE.md` is never written by the plugin. |
| PRD-7 | Works on macOS, Linux and Windows, and in single-package repos and polyglot monorepos. |
| PRD-8 | What the next step needs is on file: after Define, the build works from the change file and the state file's plan sections at every size, so a later session, a reviewer or a teammate needs nothing from the conversation. Each commit names the record's path. |

## 8. Success measures

The plugin collects no metrics. The primary measures come from the eval harness, which runs the same task with the plugin and with plain Claude:

| Measure | Target (plugin vs plain, same task) |
|---|---|
| Agent time, to local green and the PR (waiting on CI not counted) | at most 1.2x on S, 4x on M, 2x on L (against plain Claude plus a review) |
| Tokens | at most 1.2x on S, 3x on M, 2x on L (the same baseline) |
| Hidden acceptance and regression tests | held level |
| The user's time reading and approving | not counted |

Measured so far (the eval harness `eval-the-sdlc`, outside this repo, one run per arm unless noted; ratios against plain Claude, plus a review step from `f06c56c` on; hidden tests held level in each round):

| Commit | Size, runs per arm | Time | Tokens |
|---|---|---|---|
| `c925268` (2.0) | L (gh-rising), 1 | 1.88x | 3.6x |
| `f06c56c` (2.1) | S, 1; M, 1 | S 1.12x; M 4.5x | — |
| `83de649` | M, 1 | 4.1x | 2.2x |
| `1817fc0` | M, 3 | 3.90x (median) | 2.34x |
| `7c9b385` | M, 1 | 3.97x | 2.30x |
| 3.5.0-rc.5 | S, M low | — | +62% (S) and +97% (M) against 3.4.0, quality unchanged, so its added checks were withdrawn |
| `bf620c0` (3.10.0) | M, 1 (the next row's baseline round) | 4.00x | 4.20x (main session 2.72M, subagents 442k) |
| `a5b0710` (main after 3.10.0) | S, 1; M, 1 | S 2.11x (a 28 s baseline: noise); M 3.35x | S 1.58x; M 3.21x (main session 2.18M, subagents 233k) |

M held at 3.9–4.1x time, at the 4x bar, and 2.2–2.3x tokens, inside the 3x bar, until 3.5; S was inside its time bar once; the one L round was inside its time bar and over its token bar. Nothing was measured on 3.6 to 3.9. On 2026-11-16, M's tokens were over the 3x bar: the plugin's M round grew from 1.4–1.5M tokens (`83de649`, `7c9b385`) to 3.16M at 3.10.0, nearly all in the main session, so the growth came in between 3.5 and 3.10. The commits after 3.10.0 brought it down to 2.42M (3.21x), still over. Every round held the hidden tests level, and the blind review rated the plugin's M work higher (tests). The extra tokens are mostly cache reads: M cost 2.10x in USD at list prices, S 0.96x. One run each: a direction, not a size.

The domain model (spec 13) was measured against itself, not plain Claude: `b03a992`, five cumulative changes to one ledger (`eval-the-sdlc` task `seq-objects`, headless, one run per arm), `objects` off vs on. On used 0.84x the tokens of off over all five, 0.89x over the three steps both arms sized alike, and +0.3% on the one low-risk M both ran as M; after the fifth change off named the credit object two ways (credit, refund) and on one. Hidden tests passed in both. Off matches 3.11.0 by construction (`brief.py` and doctor print the same bytes). One run: the step ratios spread from 0.49 to 1.23, and on sized two steps S where off chose M.

For a team rollout, from repo artifacts: reviews chosen and their findings (the change file's `## Review`), deviations per feature, `CLAUDE.md` under 60 lines, a shrinking baseline, and repos on the current scaffold (`/sdlc:status`).

## 9. Constraints and dependencies

- **Runtime:** Claude Code, Codex, Cursor or Antigravity with plugin support; `git`; Python 3.9+; `gh` for PR and code-review commands; Node for the brainstorm companion; Git Bash for Claude Code on Windows.
- **Model calls:** the security-guidance companion's commit and push reviews use the Claude API (API key or Claude Code's OAuth token); without credentials those reviews are skipped and doctor says so. Review's security review is a subagent and needs none.
- **Licensing:** MIT plugin; bundled Superpowers (MIT), GitHub Spec Kit (MIT), Anthropic Claude Code plugins (Apache-2.0).

## 10. Release scope

The [changelog](../CHANGELOG.md) is the per-release record. The current release line is 3.x: setup, upgrade and eject, doctor and status; four phases (Define, Build, Review, Ship) with the same record at every size; intent before code; the build like plain Claude with `verify.py`'s red-first evidence; reviews recommended after the build; Learn before the final commit; green locally and on CI; a stop at the PR; scope tracing, UI design-system enforcement, the model router, and Codex, Cursor and Antigravity as hosts with hooks and the `sdlc-invariants` CI check.

## 11. Known gaps and open questions

- **The flow is measured thinly.** §8 lists the rounds: M several times, S and L once each, and none on 3.6 to 3.9. Review's per-command cap is enforced (ADR 0012); a probe hidden behind a project command (`npm test; node probe.js`) escapes it. Build's `verify.py` evidence (ADR 0013) is tamper-evident, not tamper-proof ([spec 04](specs/04-verification.md#known-gaps)).
- **Prompt-only guarantees:** apart from the model router, phase and hard-stop rules rest on instructions plus the user's approval. Mechanical are `verify.py`'s red records and drift check, freshness, Review's 120 s command limit, guardrails, the surface check, file ownership, the model router, the role guard's file-tool limits, the secrets guard, Ship's check of Review's verdicts and the trust anchor (a passing full run of the current code to leave Review, a review's `VERDICT: FAIL` unless waived), which makes a change visible rather than preventing it. The review recommendation, one question at a time, the one CI fix and the stop at the PR are instructions; nothing enforces them. Each spec marks which is which; their Known gaps sections list the rest.
- **Reviewers and the qa-tester keep Bash,** so a shell edit, a reviewer's own script or reading source is only instructed against ([specs 03](specs/03-scope-and-review.md), [04](specs/04-verification.md)).
- **Security-guidance** is Anthropic's plugin, turned on as a companion and not tested here; a user who turns it off keeps only Review and the hookify secret rules ([spec 05](specs/05-security.md)).
- **Outside Claude Code:** no role guard, model router, security review, `sdlc-extras` (Ralph loop), headless autopilot (`autopilot.py`) or context diet; Codex and Antigravity record `last_result: unknown` ([spec 11](specs/11-multi-agent.md)).
- **Control contract:** a hand edit to `state.md` leaves `state.json` behind; `spend` is always null ([spec 12](specs/12-control-contract.md)).
- **Generated CI** hasn't run on GitHub (YAML and local toolchains only; no `actionlint`), and setup → start → upgrade hasn't run as one continuous project.
