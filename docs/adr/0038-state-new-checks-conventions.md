# ADR 0038: `state.py new` refuses a plan that leaves out a convention its files touch

- **Status:** Accepted, 2026-12-09. Amends [ADR 0026](0026-stack-blueprints-in-setup.md) (per-stack conventions).
- **Deciders:** Tâm Mai.

## Context

ADR 0026 had Define render a stack's convention when a change first touches an area: Define named the package's
stack from its manifest and judged which areas the change touches, both from text in `flow.md` and `s-track.md`.
In the 3.27.0 smoke test (E16), Define in a full-stack Nuxt app rendered the `errors` and `tests` rules for a new
`server/api` route but not `layers`. A clearer instruction plus `scaffold.py conventions <stack> --files` didn't
help on the rerun. Sonnet on track S skipped the step entirely, naming no stack and planning no render. One bullet
in a long step loses to everything else the agent is doing, as with the memory rule ([harness prompt outweighs
project text](../../knowledge/gotchas/harness-prompt-outweighs-project-text.md)).

## Decision

The check moves into code, at the one call every S, M and L plan makes. `scaffold.py` names each package's stacks
from its manifest (`detect_stacks`: the same mapping Define used, `nuxt-fullstack` and the one-deployable `node`
included), and `conventions_owed` matches the files the tasks name against each rule's `paths:`. `state.py new`
refuses a plan when an owed rule isn't named by a task, naming each rule and the command that renders it, and writes
nothing. `scaffold.py conventions --files <paths>` shows the same list beforehand. A workbench's tasks name app
repos' files, rendered there with `--root`, so `new` doesn't check them.

## Consequences

- A convention can't be skipped by an agent that doesn't read or follow the step; the refusal costs one call.
- The stack is named in code after all. That contradicts no decision: ADR 0026's "no resolver code" is about choosing
  a stack at setup, which stays a table the agent applies.
- The manifest only picks among the plugin's allowlisted stacks; it never names a path or a stack itself.
- Files a task doesn't name aren't checked: a plan that hides files from its tasks is drift, which `verify.py`
  reports.
- Any error in the check lets the plan through, so a broken manifest never blocks Define.
