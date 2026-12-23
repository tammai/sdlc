---
paths:
  - "skills/**/*"
  - "agents/**/*"
  - "commands/**/*"
---

# Skills, agents and commands

- Name model tiers (cheap, standard, top) and point at Model Selection; never write "the most capable model" — why: [model tiers by name](../../knowledge/conventions/model-tiers-by-name.md)
- A dispatch template's `model:` placeholder stays required.
- Frontmatter descriptions are plain sentences: no `: ` unless quoted, examples go in the body; run `claude plugin validate .` — why: [colon breaks YAML](../../knowledge/gotchas/frontmatter-colon-breaks-yaml.md)
- A `SKILL.md` stays under 20,000 characters (Claude Code truncates a longer one after compaction): move detail to a `references/` file; `tests/test_plugin_files.py` fails at the limit. `setting-up-projects/SKILL.md` sits within a few dozen characters of it (3.20.0): a new setup step is a one-line row pointing at its own `references/<step>.md`.
- A phase step that needs a reference names it in that step: a line read in Define isn't followed in Build, and a fresh session or a part never read it (3.25.0: Build never pointed at ui-work.md, so impeccable could be skipped there)
- A file the agent must have whole when a phase starts is printed by the script that starts it (`state.py advance` prints `steps`), not only named by path: given the path, Sonnet read `flow-review.md` to line 30 and `flow-ship.md` after Learn was due (3.29.0, ADR 0040)
- Text the user must see verbatim is printed by a script, short and complete: a session cuts what is long and adds what is missing (a new file, a server that stops), so print those facts too. It took four smoke runs on the context diet's table (3.30.1, PR #223)
- A phase step the agent must not skip is checked by a script the phase already calls (`state.py new`, `verify.py`), not only written in a reference: Sonnet skipped Define's conventions bullet twice (3.27.0) — why: [project text loses](../../knowledge/gotchas/harness-prompt-outweighs-project-text.md)
- The M flow files and `s-track.md` are re-read on every call of a feature: `tests/test_process_text_size.py` caps their size. Before raising a cap, remove text that restates another phase file or the orchestrator (**Asking**, **Configured skips**); raise it only for a new rule (2026-12-12, BENCH-03)
- `s-track.md` and the M flow files sit at their size caps (3.35.0: 0 and 9 characters free): a new trigger goes in a script the step already runs or names, whose output and refusal carry the detail; flow text gets one clause, traded for text it replaces (`security_signals.py`)
- `commands/start.md` below its `# SDLC Orchestrator` title is built from `skills/orchestrator/SKILL.md` by `scripts/hosts.py build`: edit the skill, never that part of the command. The hand-kept copy had lost two rules by 3.35.1 (the control-app sentence, Model selection)
