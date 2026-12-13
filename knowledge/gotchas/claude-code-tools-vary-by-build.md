---
type: gotcha
title: A Claude Code build may lack a tool or a question field the plugin's text names
description: Claude Code 2.1.346 has no Grep tool and refuses an option's preview; name the fallback first.
tags: [claude-code, hooks, skills]
updated: 2026-12-13
---

# A Claude Code build may lack a tool or a question field the plugin's text names

## Symptom
In the 3.30.0 smoke test (Claude Code 2.1.346):
- The secrets guard's deny reason said "use the Grep tool" first. The session answered "No such tool available: Grep".
- Context diet put its plugin table in an `AskUserQuestion` option's `preview`. The client refused it ("Only an option's label and description are shown here"), and the retry dropped the table.

## Cause
The tools a session has, and the fields its question tool shows, depend on the Claude Code build and its settings. The plugin's text was written against a build that had both.

## Fix
- Name the tool every build has first (`rg`, `git grep`, Bash), and add the optional one after it, "where the session has one".
- Put text the user must see in the question's own text, never only in `preview`. When the tool refuses that too, end the message with the text and ask as plain text.
- When a smoke test meets a missing tool, check the deny reasons, rules and references for the same name (`grep -rn "Grep tool"`).
