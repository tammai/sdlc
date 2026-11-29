# B2 plan: baseline

- AC-004: `sdlc_scopes` holds the one reader: `configured_baseline`, `baseline_tests`, `baseline_value_problem`. Ship (`configured_baseline` is the same function; `baseline_rows` wraps `baseline_tests`), scaffold's `baselined_tests`, doctor and the trust anchor call it; CI's `baseline_named`/`baseline_rows` mirror it (parity test). Doctor warns on a non-string or blank `baseline` instead of crashing.
- AC-005: the trust anchor reads the configured baseline at Base: and now, and says when config's `baseline` moved since Base:.
- AC-006: CI's growth check compares with `--base` and each active feature's Base:, at the path config named there (a moved file compares with its old one); the waiver counts only tests listed at an active feature's Base:. CI and Ship refuse a coverage-threshold failure beside listed tests (`NON_TEST`) and a short name matching two listed tests (`baseline_listed`).
