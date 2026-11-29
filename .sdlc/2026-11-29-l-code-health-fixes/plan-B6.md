# Part plan: 2026-11-29-l-code-health-fixes B6

**Record:** `.sdlc/2026-11-29-l-code-health-fixes/change.md` · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **One git runner** — AC-015
   - Files: `hooks/gitq.py` (new), `hooks/gitutil.py` (`_git` on GIT_CMD), `hooks/diffstate.py`, `hooks/security_reminder_hook.py`, `hooks/guarded_changes.py`, `hooks/read_only_watch.py`, `hooks/reporesolve.py`, `hooks/sdlc_review_gate.py`, `hooks/sdlc_scopes.py`, `hooks/session_status.py`, `hooks/verify_freshness.py`, and the scripts `brief`, `capabilities`, `code_health`, `context_diet`, `diff_stats`, `doctor`, `objects`, `prune`, `scaffold`, `ship`, `spec_lock`, `state`, `verify`
   - Kept on subprocess (both on GIT_CMD): `gitutil._run_git_on_review_paths` (splits on E2BIG) and `get_git_diff`'s bounded read.
2. **One config reader** — AC-016
   - Files: `hooks/sdlc_scopes.py` (`repo_config`, `_committed_config`, `_anchor_entry`), and its callers in `scripts/`
3. **Shared review-findings helpers** — AC-017
   - Files: `hooks/security_reminder_hook.py` (`_finding_snapshot`, `_read_previous_findings`, `_merge_findings`, `_record_findings`, `_run_review`)
4. **Each small copy once** — AC-018, AC-021
   - Files: `hooks/hookify_run.py` (new), `hooks/stop.py`, `hooks/userpromptsubmit.py`, `hooks/pretooluse.py` (`_guarded_root`), `hooks/role_guard.py` (`word_end`), `hooks/sdlc_scopes.py` (`_repos_list`), `hooks/gitutil.py` (`_sweep`), `hooks/diffstate.py`, `templates/project/ci/invariants.py` (`emit`, `_app_repos`)

## Public Surface

- export `gitutil.git_run` — AC-015 (named `gitq.run` / `gitutil._git` as built)
- export `sdlc_scopes.repo_config` — AC-016
