---
paths:
  - "tests/**/*"
---

# Tests

- Start shell scripts with `helpers.BASH`, never a bare `"bash"` — why: [bare bash is WSL on Windows](../../knowledge/gotchas/windows-bash-is-wsl.md)
- Run the suite on Python 3.10 only (`py -3.10 tests/run_parallel.py`, or `-m unittest discover -s tests -t tests` one test at a time), not the default `python3` as well: below 3.15 it shows the cp1252 crashes 3.15's UTF-8 default hides — why: [Windows stdout encoding](../../knowledge/gotchas/windows-stdout-encoding.md)
- On Windows, run it from Git Bash, not PowerShell: there `bash` is WSL's, and the ralph, contract-check, doctor and launcher tests fail with `No such file or directory` — why: [bare bash is WSL on Windows](../../knowledge/gotchas/windows-bash-is-wsl.md)
- Run a hook the way hooks.json does: with `sys.executable` (3.10 here) set `PYTHONUTF8=1`, compare repo roots as paths (git spells them `C:/x` on Windows), and remove a `.git` with `helpers.rmtree` (git's objects are read-only) — found when 15 tests failed only on Windows (2026-11-23)
- Never name a test helper after a `unittest.TestCase` method (`fail`, `run`, `debug`): every assertion reports through `self.fail`, so a helper called `fail` swallows each failure and the test passes with no code behind it (found when a red step said the new tests passed before the hook existed, 2026-11-19)
- A test that reads an older commit (a feature's Base, a tag) checks `git cat-file -e` first and skips with the reason when it's missing: CI checks out one commit. Why: [CI checks out one commit](../../knowledge/gotchas/ci-checkout-has-one-commit.md)
