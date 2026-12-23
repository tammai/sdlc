---
type: gotcha
title: What Claude Code sends hooks, checked live
description: A failed Bash call is PostToolUseFailure; subagent calls carry agent_type; updatedInput alone keeps permissions; a background task's notice fires UserPromptSubmit; Post hooks get the cwd after the command.
tags: [hooks, claude-code]
updated: 2026-12-23
---

# What Claude Code sends hooks, checked live

## Symptom
A hook on `PostToolUse` Bash never sees a command that exits non-zero, so the freshness hook ignored every failing full test run (a baselined failure kept a package stale forever).

## Cause
A non-zero exit arrives as `PostToolUseFailure`, with `error` ("Exit code 1") and `is_interrupt`, and no `tool_response`. Tool calls made inside a subagent fire the same hooks, with `agent_type` (`sdlc:<agent>` for this plugin's agents, `general-purpose` otherwise) and `agent_id`; calls from the main session have neither.

A Bash call's `tool_input` carries `command`, `description`, `timeout` (ms, when given) and `run_in_background`. A PreToolUse hook can return `hookSpecificOutput.updatedInput` with no `permissionDecision`: the call runs with the new input and the user's permission rules still decide (checked live on 2.1.310: a lowered `timeout` reached PostToolUse, and an unallowed `touch` was still refused in `-p`). `updatedInput` replaces the whole input, so copy every field. Adding `permissionDecision: "allow"` would skip the permission prompt. A command that runs past its `timeout` isn't killed: the call returns and the command moves to the background. To kill it, prefix `timeout -k 5 <s>` in `updatedInput`: permission rules match the command through that wrapper (an allow-listed `python` ran unprompted), but not through `bash -c '…'`, which asks, and slips past the user's deny rules, so never rewrite to that.

`CLAUDE_PROJECT_DIR` is the folder the session started in, not the repo a call acts in: a session started in a workbench folder above several repos gets that folder, so a hook reading `.sdlc/` or `.claude/hookify/` from it finds nothing. A session that enters a git worktree inside the project (`.claude/worktrees/<name>`) keeps it on the main checkout, so the main checkout's active feature gated calls in the worktree until `sdlc_scopes.session_project` (2026-11-25). Under `hosts/hook.py`, Codex hooks get no `CLAUDE_PROJECT_DIR` of their own; Cursor and Antigravity get the workspace root. But hooks inherit the agent's environment, so Codex started from inside a Claude Code session (its terminal, or a session that runs `codex`) hands its hooks that session's `CLAUDE_*` variables, a stale `CLAUDE_PROJECT_DIR` included (reported by microsoft/TokenEconomizer's `docs/PLUGIN.md`, which detects the host from the payload's `turn_id` instead; not re-checked here). And `.sdlc/config.json` doesn't mark every repo using sdlc: features run without `/sdlc:setup` leave `.sdlc/` with no config, so "is this an sdlc repo" means `.sdlc/` exists.

A background command that ends fires `UserPromptSubmit`, with a `prompt` starting `<task-notification>` (checked live on 2.1.354, headless, 2026-12-22). A gate that takes "the user's next message" as their reply took it too: a review cap unlocked with no reply from the user. `user_answer.from_user(data)` is false for such a prompt; a hook that reads a reply from `UserPromptSubmit` checks it first.

PostToolUse and PostToolUseFailure carry the `cwd` **after** the command: `cd sub && echo one` from the repo arrives with `cwd` `<repo>/sub` when the `cd` carried over (checked live on 2.1.356, 2026-12-23), and PreToolUse of the same call has `<repo>`; both carry the same `tool_use_id`. The freshness hook joined the command's own `cd` onto that and read `sub/sub`, so in a monorepo the very command its block names never cleared it. A Post hook that needs where a command ran reads `call_cwd.before(data)`.

A PreToolUse hook may answer `permissionDecision: "ask"`. With nobody to answer (headless, 2.1.355, 2026-12-23) the call doesn't run under `default`, `auto` or `bypassPermissions`. In an interactive session, auto mode included, Claude Code shows "Hook PreToolUse:Bash requires confirmation for this command:" with the reason, then "Do you want to proceed? 1. Yes 2. No" (3.34.0 smoke).

Every hook payload carries `transcript_path`, and the first line of that file with a `timestamp` (within its first few lines; checked on 2.1.356, 2026-12-23) is when the session began. `hooks/work_loss.py` `session_start` reads it to tell a file the session wrote from one that was there before. A resumed session keeps the first timestamp.

## Fix
Register a hook that cares about failures on `PostToolUseFailure` too (`hooks/hooks.json`). Key role checks on `agent_type` (`hooks/role_guard.py`). Find the repo a call acts in with `sdlc_layout.target_repo` rather than trusting `CLAUDE_PROJECT_DIR`, and read the session's project through `sdlc_scopes.session_project(cwd)`, never the variable itself. Change a call's input with `updatedInput` alone (`hooks/prove_budget.py`). The exit is the tests' only when nothing runs after them: `| tail` or `; echo $?` report their own (`verify_freshness.exit_is_the_tests`).

## How to detect early
Log raw hook input with a throwaway `--settings` file in a scratch repo and run one headless session (`claude -p … --settings`), as done on 2026-10-23; then check the plugin's own registrations in a `--plugin-dir` session.

**Stop can run before the reply is in the transcript: read `last_assistant_message`.** In the 3.35.1 smoke test (Claude Code 2.1.357) a Stop hook read `transcript_path` before the turn's last assistant text entry was there, so a check on the reply saw none and sent back a reply that was already right; waiting 3 s for the entry still missed it in one run of three. Stop's input carries the reply itself as `last_assistant_message` (logged 2026-12-23, with `prompt_id`, `effort`, `model`, `background_tasks`): a Stop hook that judges the reply reads that, and the transcript only for what came before it (`hooks/doctor_table.py`).

## Related
- [Windows stdout encoding](windows-stdout-encoding.md)
