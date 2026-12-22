---
type: convention
title: Name model tiers, never "the most capable model"
description: How skills, agents and commands say which model a subagent runs on.
tags: [skills, agents, models]
updated: 2026-12-11
---

# Name model tiers, never "the most capable model"

Say *cheap*, *standard* or *top tier* and point at Model selection in `skills/orchestrator/SKILL.md`. Each tier's model is config `models` (ADR 0040): by default cheap and standard map to `sonnet` and top to `opus`; `session` runs a subagent on the session's model (`haiku` only for an Explore lookup: the model router denies it elsewhere, ADR 0042). Every review runs on the top tier. Fable is used only when the user opts in (`/sdlc:setup models top=fable`, or `Top model: fable` in `state.md`).

**Why:** "the most capable available model" and "one tier above" resolved to Fable, which the user never asked for. The `model_router.py` hook now denies such dispatches during an active feature, but outside one only the wording protects.

- Good: "dispatch the review on the top tier (see Model selection)."
- Bad: "dispatch the final review on the most capable available model."

## Related
- [ORC-FR-014, ORC-FR-015](../../docs/specs/02-orchestration.md)
