# ADR 0043: The Review hook refuses fewer harmless commands

- **Status:** Accepted, 2026-12-22. Amends [ADR 0012](0012-enforced-prove-budget.md) (which commands the cap refuses).
- **Deciders:** Tâm Mai.

## Context

Over 16 live M and L runs, `hooks/prove_budget.py` refused about 9% of the shell commands, for how they were written and
not for how long they ran ([audit](../audits/2026-12-22-limits-and-effort.md)): `time` before the project's own tests, a
hash or `git ls-tree` beside another read, one step per line. The agent wrote each one again in another form.

## Decision

The limit stays: 120 s for a command that isn't the project's own, one slow step a call, none in the background. The hook
now reads more forms before it refuses:

1. **`time` and `NAME=value` in front** of a command stay in front of the kill (`time timeout -k 5 120 …`), and the
   project's own command keeps its name behind them. Claude Code's deny rules look past all three (checked live).
2. **More quick reads chain freely,** also beside the project's command: hashes, `sort`, `diff`, `stat`, `git ls-tree`,
   `git hash-object`, `git -C <dir> …`, `python3 --version` and the like. The list is in the hook.
3. **A newline separates steps** like `;`, and quoted text is only text: a `$(` or a newline inside single quotes no
   longer refuses the call.
4. **The plugin's own scripts are known through a variable** the same call set to plain text (`P=…; python3 $P/state.py`).

Loops (but, from 3.35.3, a `for NAME in <words>` loop whose every step is a quick read), `$(…)`, heredocs, subshells and two slow steps are still refused: the hook can't put one kill around them without
hiding the command from the user's deny rules (ADR 0012).

## Consequences

- Replayed on the same runs, 63 of the 109 refused commands are still refused, and nothing allowed before is refused.
- Three reading mistakes are fixed: `echo $'\'' ; sleep 900 # '` and a command starting with `&` ran with no limit, and
  `\"` inside double quotes ended the string. Text the hook can't read safely (`$'…'`, a quote inside a comment) is refused.
- Checked by running 4,500 random commands the hook allows in zsh and bash with a stand-in slow program: only a sourced
  file (`. script`) runs without the limit, as before, since it must run in the same shell.
