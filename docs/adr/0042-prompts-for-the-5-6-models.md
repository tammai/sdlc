# ADR 0042: Prompts for the 5.6 models: the built-in PR review, a line per step, Haiku for lookups

- **Status:** Accepted, 2026-12-22. Amends [ADR 0011](0011-track-cost.md) and [ADR 0040](0040-model-tiers-budget-and-phase-files.md) (no Haiku anywhere).
- **Deciders:** Tâm Mai.

## Context

Opus 5.6, Sonnet 5.6, Fable 5.2 and Haiku 5.5 are out. An audit of every prompt in the plugin looked for text written
for weaker models that holds these back. The core flow was mostly sound; what limited them was mainly vendored text:

- **`/sdlc:code-review`** ran a fixed pipeline: five Sonnet reviewers, one told to do "a shallow scan" and avoid
  context, a scoring agent per issue, and everything under 80 dropped. Every other review here runs on the top tier
  and reports each finding with its confidence.
- **"Say nothing of your own"** while work goes as planned. These models follow that closely, so a long run looks stuck.
- **Haiku was denied everywhere**, decided before Haiku 5.5, which has effort levels and a 1M context.
- **Shouted or absolute rules** in the vendored skills. The TDD skill's "Delete it. Start over", followed literally,
  could delete a user's code; the verification skill asked for a fresh run before any positive statement.

The audit read the prompts; [the live check](../audits/2026-12-22-limits-and-effort.md) came after.

## Decision

1. **`/sdlc:code-review` calls Claude Code's built-in `code-review` skill** with `high --comment`. An agent without it
   gets one fresh `code-reviewer` on the top tier, and both its confirmed and unconfirmed findings are posted.
2. **One line as each step starts**, `<Phase> · <part> · <step>` and a few words. Between steps, still quiet.
3. **Haiku may run an Explore lookup**, when the dispatch names it and the standard tier isn't raised. The default
   doesn't change: an Explore with no model runs on the session's. Reviews, planning, code and `code-explorer`'s
   analysis never run on Haiku.
4. **Fable stays opt-in**, for its price: twice Opus's per token.
5. **The vendored skills and agents are reworded** where they were unsafe, named another company's rules or drove
   repeated checks. NOTICE.md lists them, so a re-sync doesn't bring the old text back.

## Consequences

- A PR review on Claude Code follows the built-in skill's changes and its choice of model, which sdlc doesn't control.
  At `high` it leaves out nits and bugs that predate the change.
- A wrong Haiku lookup can mislead the step that asked for it. `.sdlc/.work/dispatches.jsonl` logs each one.
- Kept after [a check of each](../audits/2026-12-22-limits-and-effort.md): Sonnet's `effort: high`, Review's 120 s
  budget, QA's budget and the round cap. `high` found more real bugs than `medium`; nothing showed the others holding the models back.
- Live, old against new: `/sdlc:code-review` posted more real findings at about half the cost; a small `/sdlc:start` fix
  was as good either way. M and L features passed every hidden check either way.
- The review budget hook refused about 9% of the shell commands in an M or L run for their form;
  [ADR 0043](0043-review-hook-reads-more-forms.md) loosens it.
