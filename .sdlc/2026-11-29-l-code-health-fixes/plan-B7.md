# Part plan: 2026-11-29-l-code-health-fixes B7

**Record:** `.sdlc/2026-11-29-l-code-health-fixes/change.md` · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **Host hook runs scripts in parallel** — AC-019
   - Files: `hosts/hook.py`, `tests/test_code_health_fixes_b7.py`
2. **A workbench command is lexed once per dialect** — AC-020
   - Files: `hooks/role_guard.py` (`_lex_cached`)

## Public Surface

- none
