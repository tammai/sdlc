---
type: gotcha
title: The harness's system prompt outweighs a line of project text
description: Why agents kept saving lessons to auto-memory despite CLAUDE.md and the rules saying not to, and what fixed it.
tags: [hooks, knowledge, memory]
updated: 2026-12-09
---

# The harness's system prompt outweighs a line of project text

## Symptom
`CLAUDE.md`, `.claude/rules/sdlc.md` and `sdlc:managing-knowledge` all said a lesson goes into the repo, never only into the agent's memory. Agents still wrote feedback and project memories to Claude Code's auto-memory and left `knowledge/` untouched (3.23.0).

## Cause
Claude Code's own system prompt describes the memory folder at length and tells the agent to save feedback and project facts there. One project line saying the opposite loses to it.

## Fix
When project text contradicts a standing instruction from the harness, don't add more text: gate the action. Here a hook acts at the moment the agent writes, which the rule line never did. 3.23.0 denied the memory write ([ADR 0036](../../docs/adr/0036-memory-lessons-go-to-the-repo.md)). That cost a turn, and sometimes the agent dropped the lesson. Now `hooks/memory_sync.py` lets the write through and copies it into `knowledge/memory/` ([ADR 0037](../../docs/adr/0037-memory-lessons-sync-to-knowledge.md)). When the harness's action is harmless and only its destination is wrong, copying the result beats denying it.

## Second case: a step in a long skill bullet (3.27.0)
Define was to render a stack's convention on a change's first touch, from one bullet in `flow.md` and `s-track.md`. In the 3.27.0 smoke test (E16) it rendered two of three rules; after the text was sharpened and given a script to ask, Sonnet on track S skipped the step entirely. Nothing in the harness contradicts it: the step simply loses to the rest of a busy phase. What held was a check in the script every plan already calls: `state.py new` refuses a plan that leaves an owed rule out, and the agent fixed the refusal at once ([ADR 0038](../../docs/adr/0038-state-new-checks-conventions.md)).

## How to detect
A smoke-test item that depends on the agent doing one step from a reference fails, or passes only on a stronger model. Before adding words, ask which script call the phase can't avoid, and check there.

