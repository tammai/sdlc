# Part plan: 2026-11-29-l-code-health-fixes B5

**Record:** `.sdlc/2026-11-29-l-code-health-fixes/change.md` · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **Dead code out** — AC-014
   - Files: `hooks/llm.py` (`analyze_security_concerns`), `hooks/security_reminder_hook.py` (re-exports, `atomic_check_counter`), `hooks/diffstate.py` (`save_baseline_sha`), `hooks/gitutil.py` (`extract_file_paths_from_diff`), `hooks/extensibility.py` (`PATTERNS_BASENAMES`), `plugins/sdlc-stepper/hooks/desktop.ts` and `register.tsx` (the `'blocked'` state), `skills/brainstorming/scripts/start-server.sh`, `server.cjs`, `helper.js`, `NOTICE.md`, `tests/test_code_health_fixes_b5.py`
   - Kept: `_call_claude_dual_or`'s fallback for items without filePath/vulnerableCode (harmless, general); `nextReconnectDelay` (used in helper.js).

## Public Surface

- none
