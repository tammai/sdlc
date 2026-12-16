---
paths:
  - "scripts/**/*"
---

# Scripts

- A script that prints non-ASCII (`ensure_ascii=False`, emoji, arrows) calls `sys.stdout.reconfigure(encoding="utf-8")` first — why: [Windows stdout encoding](../../knowledge/gotchas/windows-stdout-encoding.md)
- Read a subprocess's output (git especially) with `encoding="utf-8", errors="replace"`, never `text=True`: the code page crashes on non-ASCII paths and bytes — why: [Windows stdout encoding](../../knowledge/gotchas/windows-stdout-encoding.md)
- A command the agent runs to wait on someone else's approval says so in its name and never carries a `pass` flag: Claude Code's auto-mode permission check blocks `advance 2 --gate pass` as the agent approving its own plan (`state.py await-approval`, 3.31.3)
- A script that writes into a feature's work folder makes it first: an S feature in the new layout has only `.sdlc/state/<name>.md`, no folder (`observe.py`, 3.31.5)
- A command that exits 127 (9009 from cmd.exe) wasn't found on this machine: report it as can't-run, never as the check failing (`observe.py`, 3.31.5)
