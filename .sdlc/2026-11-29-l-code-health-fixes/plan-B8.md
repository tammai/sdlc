# Part plan: 2026-11-29-l-code-health-fixes B8

**Record:** `.sdlc/2026-11-29-l-code-health-fixes/change.md` · **Backlog:** [backlog.md](backlog.md)

## Tasks

1. **Shared fixtures in helpers.py** — AC-022
   - Files: `tests/helpers.py` (git, git_out, scaffold, write_config, ask_user_question), and the test files that used their own copies
2. **Repeated tests merged, unique assertions kept** — AC-023
   - Files: `tests/test_workbench.py`, `tests/test_setup_skill_shell.py`, `tests/test_doctor.py` (setUpClass), `tests/test_ship.py`, `tests/test_recorded_tests.py`, `tests/test_ci_baseline.py`, `tests/test_test_lock.py`, `tests/test_spec_backed_mode.py`, `tests/test_modes.py`, `tests/test_objects_review.py`, `tests/test_stack_blueprints.py`, `tests/test_approval.py`, `tests/test_trust_anchor.py`, `tests/test_review_rounds.py`, `tests/test_code_health.py` (+ the two folded files removed), `plugins/sdlc-stepper/tests/stepper.test.tsx`

## Public Surface

- none
