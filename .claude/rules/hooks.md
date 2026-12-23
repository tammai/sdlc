---
paths:
  - "hooks/**/*"
  - "core/**/*"
---

# Hooks

- A hook stays silent outside the state it guards (no `.sdlc/` feature, wrong stage) and never blocks on its own error: catch, exit 0, no output.
- Deny or block with `hookSpecificOutput.permissionDecisionReason`; `systemMessage` only reaches the user.
- Output stays ASCII (plain `json.dumps`), or call `sys.stdout.reconfigure(encoding="utf-8")` first — why: [Windows stdout encoding](../../knowledge/gotchas/windows-stdout-encoding.md)
- A hook that judges a Bash command by its text sees only what the agent typed: keep `git commit` in the visible command, and move work out of a guarded stage rather than widening a parser — why: [hooks read command text](../../knowledge/gotchas/hooks-read-command-text.md)
- A change to what a state-file field means bumps `Process:` and ships a `state.py` migration that also clears the runtime stores remembering the old value — why: [state format change](../../knowledge/gotchas/state-format-change-needs-marker-and-cache-clear.md)
- A gate the user's answer lifts counts only that question's own answer, compared exactly, and only a typed phrase that is exactly the gate's word; never "the next prompt" when a resumed session or autopilot could send it — why: [question-tool answer](../../knowledge/gotchas/question-tool-answer-is-not-a-prompt.md)
- Every behavior change gets a subprocess test through `tests/helpers.py` `run_hook`.
- Read a subprocess's output (git especially) with `encoding="utf-8", errors="replace"`, never `text=True`: the code page crashes on non-ASCII paths and bytes — why: [Windows stdout encoding](../../knowledge/gotchas/windows-stdout-encoding.md)
- A check sampled at Stop runs once more on the first Stop that sees its feature finished: one turn can change a feature and finish it between two Stops (trust anchor, 3.20.1)
- A setting that loosens a check holds its accepted value until the user replies, measured against that value, never the default — why: [pending relaxation](../../knowledge/gotchas/a-pending-relaxation-compares-to-the-accepted-value.md)
- A guard's subprocesses (git especially) share one time budget well inside its `hooks.json` timeout, then fail closed: Claude Code lets the call through when a hook is killed at its timeout (the secrets guard's git listing, 3.30.3)
- A gate that asks another process (the control app, CLP-FR-014) counts only a reply that repeats what was asked (subject, repo, key, digest) and fails closed on no endpoint, no answer in its budget or a reply it can't read; its refusal tells the agent where the approval happens, never to ask in the session the app can't see (3.31.0); moving approvals to the app moves every stop the flow makes, prose-only stops included (the high-risk M stop, 3.31.2), and the session status line says the app counts, or the agent invents where to approve
- A gate on an agent-written record watches only what verification reads, and shows a change that only adds checks without blocking: otherwise the flow's own writes (Review's Decisions, a fix's new AC) make it ask every round (trust anchor, 3.31.4)
- A Stop hook that needs the user's word says it in a `systemMessage` and has the next prompt carry it to the agent, never a block: Claude Code labels a blocked Stop "Stop hook reported a problem", which users read as an error; block only where no one is watching (a headless `SDLC_AUTOPILOT` session) (trust anchor, 3.31.5). Sending the agent back once to finish its own reply (doctor's table, `stop_hook_active` ends it) is not that, and may block (3.31.7)
- A check on what a subagent runs on judges the model Claude Code will use: with no `model` in the dispatch, that is the plugin agent's own frontmatter (model router, 3.31.4)
- A setting that swaps the user's decision for a rule (the guided profile at the review cap) is read at the feature's Base, never from the working config the agent can edit mid-feature (`review_rounds.guided_at_base`, 3.35.0)
- A record that makes a hook refuse later calls is removed on every path the instructions allow, the plain-text fallback included: the diet question asked in chat left its record and an hour of refused dialogs; the user's next message ends that hold, which is safe only because the hold guards a question's form, not a permission (`user_answer.diet_answered`, 3.35.1)
