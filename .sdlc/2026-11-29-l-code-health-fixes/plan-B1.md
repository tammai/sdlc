# Part plan: 2026-11-29-l-code-health-fixes B1

**Record:** `.sdlc/2026-11-29-l-code-health-fixes/change.md` · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **llm.py builds its agentic prompts through review_api** — AC-001, AC-002
   - Files: `hooks/llm.py`, `tests/test_code_health_fixes_b1.py`
   - Test first: the investigate prompt holds the guidance block, and the refute prompt, refute system prompt, anchoring and formatter are review_api's (a fake SDK records each agent call)
   - Then: `_cap_files_for_prompt` wraps `cap_diff_for_prompt`; the investigate prompt comes from `build_investigate_prompt`, the anchoring from `tag_diff_anchor`, the refute prompt and system prompt from `build_refute_prompt` and `AGENTIC_REFUTE_SYSTEM`, and `_format_vulns_guidance` from `format_findings` after its severity sort. The refute prompt text was checked identical to the copy it replaces.

## Public Surface

- none
