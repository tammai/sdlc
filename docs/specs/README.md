# Specs

What the plugin does, one capability per file, drawn from the code, skills, agents and tests and kept current with them. The product view is the [PRD](../prd.md); why things are built this way is in the [ADRs](../adr/README.md).

Numbered in the order you meet them: setup first, then the lifecycle and its phases, then what runs across all of them.

| # | Spec | Capability | When |
|---|---|---|---|
| 01 | [Setup, upgrade and eject](01-setup-upgrade-eject.md) | Project setup, commands per package, generated CI, upgrades, eject | Once per repo, then per plugin release |
| 02 | [Orchestration](02-orchestration.md) | Tracks, the four phases (Define, Build, Review, Ship with Learn), the record, gates, hard stops, state and resume, `/sdlc:deploy` | Every piece of work |
| 03 | [Scope tracing and review](03-scope-and-review.md) | Scope traced from intent to diff; review facts and severity | Define, Review |
| 04 | [Verification](04-verification.md) | `verify.py` in Build (red before code, drift), reused in Review; the freshness hook, the command budget, the baseline, the black-box QA tester on request | Build, Review |
| 05 | [Security](05-security.md) | Security-guidance hooks, and a security review in Review and at commit only on a security-touched change | Always on; Review |
| 06 | [Guardrails and conventions](06-guardrails-and-conventions.md) | Policy rules, hookify engine and guardrails, lint snippets | Always on |
| 07 | [Knowledge](07-knowledge.md) | Three-tier knowledge, promotion, audit | Define; Learn on every feature |
| 08 | [Health and status](08-health-and-status.md) | `/sdlc:doctor`, `/sdlc:status`, `/sdlc:code-health`, `/sdlc:prune`, `/sdlc:context-diet` | Any time |
| 09 | [Autonomous loop](09-autonomous-loop.md) | `/sdlc-extras:ralph-loop` (the `sdlc-extras` plugin) | Optional, any time |
| 10 | [UI and the design system](10-ui-design-system.md) | Design system recorded at setup; UI rule, guardrail and reviewer | Setup; Define and Review for UI work |
| 11 | [Claude Code, Codex, Cursor and Antigravity](11-multi-agent.md) | Install per agent, host detection, a second agent joining, one `AGENTS.md` block | Install, setup, upgrade, doctor |
| 12 | [State changes and the control contract](12-control-contract.md) | `state.py`: one call per state change; `state.json`, `events.jsonl` and the reserved `commands/` inbox | Every phase move |
| 13 | [The domain model](13-domain-model.md) | `objects.md` (opt-in): objects, names, states, `DR` rules; `objects.py check` | Define, its gate, Review, Learn, doctor |
| 14 | [The closed loop](14-closed-loop.md) | Opt-in: `/sdlc:intake` and its queue (`intake.py`), owner-approved items (`Approve item`), `/sdlc:start Q-<n>`, `autopilot.py --queue`, `/sdlc:observe` after merge (`observe.py`); a control app's approvals (`control_app.py`, CLP-FR-014) | Before Define; after merge |

Requirement IDs (`SET-FR-001`, `ORC-FR-001`, …) are stable: they don't change if a spec is renumbered.

## How to read a requirement

Each requirement says how it's guaranteed:

| Tag | Meaning |
|---|---|
| `[enforced]` | Code or a hook does it, and a test in `tests/` proves it (cited as `file › test`) |
| `[instructed]` | A skill, agent or command prompt tells Claude to do it; nothing checks it mechanically (cited as the file) |
| `[vendored]` | Upstream behavior of bundled code, not covered by this repo's tests |
| `[proposed]` | Not built yet: the requirement a later change would meet |

When changing behavior, update the spec and, for `[enforced]` items, the cited test.
