---
type: gotcha
title: The harness's system prompt outweighs a line of project text
description: Why agents kept saving lessons to auto-memory despite CLAUDE.md and the rules saying not to, and what fixed it.
tags: [hooks, knowledge, memory]
updated: 2026-12-02
---

# The harness's system prompt outweighs a line of project text

## Symptom
`CLAUDE.md`, `.claude/rules/sdlc.md` and `sdlc:managing-knowledge` all said a lesson goes into the repo, never only into the agent's memory. Agents still wrote feedback and project memories to Claude Code's auto-memory and left `knowledge/` untouched (3.23.0).

## Cause
Claude Code's own system prompt describes the memory folder at length and tells the agent to save feedback and project facts there. One project line saying the opposite loses to it.

## Fix
When project text contradicts a standing instruction from the harness, don't add more text: gate the action. Here `hooks/pretooluse.py` denies the memory write and its reason names the skill to use instead ([ADR 0036](../../docs/adr/0036-memory-lessons-go-to-the-repo.md)). The deny reason reaches the agent at the moment it acts, which the rule line never did.
