# B1 plan: guards

- AC-001: `sdlc_layout` holds the one Status/Base rule (`is_active`, `is_done`, `base_of`); the commit-review gate (`_active_features`, `_finished_by`, `_workbench_feature`, `_security_touched`-path and `decide`) and `verify_freshness.feature_base` use it, so `Status: active - paused` is active for the guards and the gate alike. Dead `_active_feature` removed.
- AC-002: `model_router.problem` exempts `web-fetch` (no model) as it does `fork` (#157).
- AC-003: `invariants.check_baseline` returns `baseline_unchecked` when `git show <base>:<path>` fails and the base commit isn't there; a present base without the file still passes.
