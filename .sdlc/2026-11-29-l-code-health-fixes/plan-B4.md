# Part plan: 2026-11-29-l-code-health-fixes B4

**Record:** `.sdlc/2026-11-29-l-code-health-fixes/change.md` · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **CI cancels superseded PR runs** — AC-011
   - Files: `.github/workflows/ci.yml`, `tests/test_code_health_fixes_b4.py`
2. **The suite runs the vendored contract tests** — AC-012
   - Files: `tests/test_contracts_vendor.py` (the vendored file itself is not edited)
3. **Parser parity test** — AC-013 (manual: passes before and after; proven by a mutation)
   - Files: `tests/test_ci_parity.py`

## Public Surface

- none
