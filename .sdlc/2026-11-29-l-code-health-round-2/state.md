# 2026-11-29-l-code-health-round-2
Status: done
Process: 3
Change: .sdlc/2026-11-29-l-code-health-round-2/change.md   (this feature's record for people)
Track: L   (sized up because: 17 findings, 9 todos and issue #157; parts; footprint: 90 files)
Risk: high   (the commit-review gate's active rule, the CI baseline gate, plan approval and guarded changes change)
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-11-29
Base: 93ad9c1
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: 4bd22a8 tree f8efdece94f9361ba3c342094d487f92abfc6209
Slice: B7   Slice base: 52c631b   Slice gates: none
Current: Stage 4 – Ship

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [x] 2 Build
- [x] 3 Review   — the change file's ## Review
- [ ] 4 Ship     — PR: (Learn: knowledge, recurring-defects.md)

## How the build runs
parts in this session, back to back (the user asked to plan all, then work through them)

## Handoff
- evidence: .sdlc/.work/code-health/2026-11-29-2.md (lane notes), .sdlc/todo.md, gh issue #157

## Tasks
1. **B1 guards** — AC-001 AC-002 AC-003
   - Files: `hooks/sdlc_layout.py`, `hooks/sdlc_review_gate.py`, `hooks/model_router.py`, `templates/project/ci/invariants.py`, `tests/test_round2_b1.py`
2. **B2 baseline** — AC-004 AC-005 AC-006
   - Files: `hooks/sdlc_scopes.py`, `scripts/ship.py`, `scripts/scaffold.py`, `scripts/doctor.py`, `hooks/trust_anchor.py`, `templates/project/ci/invariants.py`, `tests/test_round2_b2.py`
3. **B3 approval, guarded, security leftovers** — AC-007 AC-008 AC-009 AC-010
   - Files: `hooks/plan_approval.py`, `scripts/state.py`, `scripts/scaffold.py`, `hooks/guarded_changes.py`, `hooks/extensibility.py`, `hosts/hook.py`, `scripts/capabilities.py`, `scripts/ship.py`, `tests/test_round2_b3.py`
4. **B4 cleanups** — AC-011 AC-012 AC-013
   - Files: `scripts`, `hooks`, `plugins/sdlc-stepper/hooks/register.tsx`, `tests/test_round2_b4.py`
5. **B5 speed** — AC-014 AC-015
   - Files: `hooks/verify_freshness.py`, `hooks/sdlc_review_gate.py`, `hooks/read_only_watch.py`, `scripts/verify.py`, `scripts/diff_stats.py`, `scripts/prune.py`, `scripts/code_health.py`, `commands/code-health.md`, `tests/test_round2_b5.py`
6. **B6 tests** — AC-016 AC-017 AC-018
   - Files: `.github/workflows/ci.yml`, `tests/helpers.py`, `tests`, `plugins/sdlc-stepper/tests/stepper.test.tsx`
7. **B7 docs and close-out** — AC-019 AC-020
   - Files: `docs`, `README.md`, `.sdlc/todo.md`, `CHANGELOG.md`, `tests/test_round2_b7.py`

## Public Surface
- export `sdlc_layout.is_active` — AC-001
- export `sdlc_scopes.configured_baseline` — AC-004
- export `helpers.decision` — AC-017

## Test lock
- `plugins/sdlc-stepper/tests/stepper.test.tsx` sha256:07f7efe55e924dfdd9a9a0263d693f8d72e8017d9a23cac6228c3e9563cfd029
- `tests/test_round2_b1.py` sha256:95723144bffa7b97181df80efe9574c3535650fc16b91f46db767271a27c8c45
- `tests/test_round2_b2.py` sha256:67ee788a82026b9d044cf4adfca14fd29f2ca735f02d0a75657e1487e06e843a
- `tests/test_round2_b3.py` sha256:fa9c825fa963319788003555a5a81a06506814863f3f048385704de7e3e6d40a
- `tests/test_round2_b4.py` sha256:0f16a75f430392488c62b9ab85b545f41d0e8785372e7ce8314e3206feefd423
- `tests/test_round2_b5.py` sha256:c4dd4d73f80c281b868f8675e2b73b8a773d523315012195ee3c41c8d515084b
- `tests/test_round2_b6.py` sha256:1c8c2b8ae3800f0eaced4abb82320e6a4d2235c23295dea1a4a1e22aee76bd3f
- `tests/test_round2_b7.py` sha256:3eb9146a307d7a71c908e4b17f424a511432fdff61e5be461428c1d59c42924c

## Gate log
- 2026-11-29 Stage 1: pass — plan approved by the user (Approve); approvals: document the limit; vendored subclass: note, no issue
- 2026-11-29 Stage 2: pass — all parts B1-B7 done; full suite 1069 OK; stepper 29 pass
- 2026-11-29 Stage 3: pass — reviews: code and security, 3 rounds (user chose the third); all findings fixed; round-3 fixes not re-reviewed

## Deviations
- 2026-11-29 setup What: sdlc setup none (the plugin's own repo); suite on Python 3.9.6 (no 3.10 here). Why: as in earlier features. Effect: verify runs the AC tests; the suite by hand.
- 2026-11-29 test-change tests/test_round2_b1.py What: the CI fail-closed check reads the baseline_unchecked code from --json output; the baseline file is staged so CI reads it. Why: plain output prints the message only, and an untracked baseline is refused before the growth check runs.
- 2026-11-29 drift hooks/sdlc_layout.py is_active is_done base_of What: the shared Status/Base rule is three small functions (is_active, is_done, base_of) rather than is_active alone. Why: the gate also reads Status: done and Base:, and AC-001 bars any other hook from keeping its own Status or Base pattern. Effect: one rule for every hook; no behaviour change beyond AC-001's.
- 2026-11-29 test-change tests/test_round2_b2.py What: the moved-baseline step removes the old file instead of git mv. Why: git mv can't move into a folder that doesn't exist yet, so the step errored before reaching the check.
- 2026-11-29 task 4 What: B1 and B2 changed files inside task 4's folder-wide file list. Why: that task names whole folders (hooks, tests, docs) where the earlier parts' files also live. Effect: none; the task's own work is still to come.
- 2026-11-29 task 6 What: B1 and B2 changed files inside task 6's folder-wide file list. Why: that task names whole folders (hooks, tests, docs) where the earlier parts' files also live. Effect: none; the task's own work is still to come.
- 2026-11-29 task 7 What: B1 and B2 changed files inside task 7's folder-wide file list. Why: that task names whole folders (hooks, tests, docs) where the earlier parts' files also live. Effect: none; the task's own work is still to come.
- 2026-11-29 drift baseline_at baseline_listed baseline_named baseline_path baseline_tests baseline_value_problem check_baseline configured_baseline feature_bases json_text What: the one baseline reader is configured_baseline, baseline_tests, baseline_value_problem and json_text in sdlc_scopes; CI's mirror is baseline_named, baseline_path, baseline_at, feature_bases, check_baseline; Ship and CI share baseline_listed and NON_TEST. Why: AC-004 to AC-006 need path, rows, the at-Base read and the strict match in each place. Effect: Ship, scaffold, doctor, the trust anchor and CI agree; the waiver and growth check only get stricter.
- 2026-11-29 test-change tests/test_trust_anchor.py What: test_the_first_record_in_a_new_work_folder_is_never_committed now expects an existing .sdlc/.work to get its .gitignore too, and an existing one kept. Why: AC-007 changes that rule on purpose (asked.json was untracked noise in an app repo whose .work existed).
- 2026-11-29 test-change tests/test_round2_b3.py What: B3's tests were written after its code; the red step was proven at Base (verify.py red --at 93ad9c1). Why: the nested-key and ignored-file designs were checked against git's behaviour first. Effect: each B3 test fails at Base, so it still guards the change.
- 2026-11-29 drift tests/test_trust_anchor.py What: the work-folder test expects the .gitignore in an existing .sdlc/.work. Why: AC-007's rule change. Effect: stricter: a hook's records never show as untracked.
- 2026-11-29 drift nested_repos key What: plan_approval gains key() and nested_repos(). Why: AC-008 keys a nested repo's feature by its path and lists those repos' waiting features. Effect: namesakes in two repos never share an approval; the session repo's records are unchanged.
- 2026-11-29 test-change plugins/sdlc-stepper/tests/stepper.test.tsx What: three desktop expectations now read 'B2 Title row' with one space, as the terminal does; the new AC-012 test records lookups through a Proxy and makes the reserved folders newest. Why: AC-012 makes both surfaces use one statusText, and a reserved folder is only reached when it sorts first.
- 2026-11-29 drift hooks/ensure_agent_sdk.py hooks/globmatch.py hooks/llm.py scripts/brief.py scripts/context_diet.py scripts/objects.py scripts/spec_lock.py claude_config_dir done_key load read_record What: B4's cleanups touch the files the report names (unused imports, dead functions, the one copy of each helper) and add claude_config_dir, done_key and sdlc_scopes.read_record; load is plan_approval's and guarded_changes' record loaders, now calling read_record. Why: AC-011 and AC-013 name these places; the task listed the folders, not each file. Effect: behaviour unchanged except the config-dir resolver now strips and expands CLAUDE_CONFIG_DIR, as the hooks do.
- 2026-11-29 test-change tests/test_code_health.py What: test_the_report_path_skips_any_existing_name_links_included pins the clock and expects <day>-<HHMMSS>.md names, calling code_health.writes directly. Why: AC-015 puts a time in report names, and a subprocess scan can't see a patched clock.
- 2026-11-29 drift tests/test_code_health.py agent_links candidate count_refs grep_words implementations is_code_file What: new agent_links and grep_words; candidate, count_refs, implementations and is_code_file take what the caller read once (located features, grep hits, the docs folder). Why: AC-014 and AC-015 name these repeats. Effect: same answers, fewer git processes and config reads; the old one-name calls still work.
- 2026-11-29 test-change tests/test_round2_b2.py What: doctor's set-up repo is built through helpers.scaffold instead of its own SCAFFOLD subprocess. Why: AC-017 routes every scaffold call through the helper.
- 2026-11-29 test-change tests/test_round2_b3.py What: the advisory report runs through helpers.scaffold with no session project. Why: AC-017 routes every scaffold call through the helper.
- 2026-11-29 test-change tests/test_round2_b7.py What: the VER-FR-045 and ADR row checks are anchored to their own table rows. Why: unanchored, they matched the row above (VER-FR-044 cites 045; ADR 0009 cites 0010).
- 2026-11-29 drift tests/test_approval.py tests/test_autopilot_spec_questions.py tests/test_ci_baseline.py tests/test_code_health_fixes_b7.py tests/test_context_diet.py tests/test_definition_of_done.py tests/test_doctor.py tests/test_guarded_changes.py tests/test_guardrails_render.py tests/test_guardrails_render_review.py tests/test_guards.py tests/test_hookify.py tests/test_host_hook.py tests/test_hosts.py tests/test_invariants.py tests/test_modes.py tests/test_objects.py tests/test_objects_review.py tests/test_objects_setup.py tests/test_objects_setup_review.py tests/test_pre_release.py tests/test_project_templates.py tests/test_recorded_tests.py tests/test_review_rounds.py tests/test_role_guard.py tests/test_scaffold.py tests/test_sdlc_layout.py tests/test_session_above_repo.py tests/test_spec_backed.py tests/test_spec_backed_fixes.py tests/test_spec_backed_mode.py tests/test_stack_blueprints.py tests/test_storybook.py tests/test_team_mode.py tests/test_test_lock.py tests/test_ui_evidence.py tests/test_user_answer.py tests/test_verify.py tests/test_workbench.py tests/test_worktree_root.py  What: B6 moved these files' private fixtures to tests/helpers.py, built their set-up repos once, and merged the duplicate workbench tests. Why: AC-016 to AC-018 (CH-8, CH-13 to CH-15); task 6 named the tests folder, not each file. Effect: same assertions (1066 to 1069: +3 B6, +2 B7, -2 merges, each merged assertion kept).
- 2026-11-29 drift .claude-plugin/marketplace.json hooks/security_reminder_hook.py What: the marketplace entry names the fifth sdlc-extras agent (feature-reviewer); the security hook's docstring no longer describes the removed areas-of-concern pass. Why: AC-019 (CH-16, CH-17). Effect: text only.
- 2026-11-29 test-change plugins/sdlc-stepper/tests/stepper.test.tsx What: the stepper's repeated stubs became answering, reviewRepo (AT_REVIEW), ship and look helpers; all 94 expects kept. Why: AC-018 (CH-15).
- 2026-11-29 test-change tests/test_round2_b3.py What: AC-009's test adds a .gitignore line hiding a whole folder that holds a manifest, and checks an ignored folder is never listed file by file; AC-008's checks a '..n' folder is keyed as nested and a folder link out is never listed; AC-010's checks four more closing-tag spellings. Why: security review r1 L1-L4 of this feature.
- 2026-11-29 test-change tests/test_round2_b1.py What: AC-001's test checks the trust anchor anchors an 'active - paused' feature (review r1 L4). Why: code review round 1 of this feature; each check fails without its fix.
- 2026-11-29 test-change tests/test_round2_b2.py What: AC-004's test checks the generated test job fetches full history when the baseline lists a test, and AC-005's that a configured path with a control character prints as 'another path' (review r1 M2, L6). Why: code review round 1 of this feature; each check fails without its fix.
- 2026-11-29 test-change tests/test_round2_b3.py What: AC-007's test checks model_router's log makes .sdlc/.work ignore itself; AC-008's checks a dialog question naming nested/z/state.md approves only the nested z; AC-009's checks an ignored .npmrc from before Base isn't reported (review r1 M4, L2, M1). Why: code review round 1 of this feature; each check fails without its fix.
- 2026-11-29 test-change tests/test_round2_b5.py What: AC-015's test checks report names order by name, never mtime (review r1 L5). Why: code review round 1 of this feature; each check fails without its fix.
- 2026-11-29 drift hooks/review_rounds.py hooks/stuck_turn.py ensure_work_dir hiding_rules holds_watched report_order shown_path  What: review round 1 fixes: guarded_changes hiding_rules/holds_watched/_mtime (a new ignore rule hiding a watched folder; ignored files count only when written since Base), sdlc_scopes.ensure_work_dir (every .work writer), trust_anchor shown_path, code_health report_order, plan_approval SKIP/nested_repos listing. Why: code review r1 H1, M1, M4, L1, L5, L6 and security review r1 L1-L4. Effect: stricter where a guard changed; M1 drops a false positive (an ignored file from before Base), documented as an agent-settable time.
- 2026-11-29 test-change tests/test_round2_b2.py tests/test_round2_b3.py tests/test_round2_b5.py What: checks for the round-2 review's fixes: notices made printable (N6); the hidden-folder item's id changes when the folder gains a manifest (N3), a project below the git top level sees its new ignore rule (N1), the freshness hook's .work ignores itself (N2); a hand-named report is never last (N8). Why: round-2 closing review of this feature.
- 2026-11-29 drift printable watched_inside  What: round-2 review fixes: guarded_changes watched_inside replaces holds_watched (a fingerprint in the item id) and hiding_rules reads git's top-level-relative source; trust_anchor printable; verify_freshness, verify.py and ship.py create .work through ensure_work_dir. Why: round-2 review N1-N4, N6. Effect: stricter; nothing a guard allowed before passes now.
- 2026-11-29 test-change tests/test_round2_b3.py What: AC-009's test adds a rule with a leading space, a folder hidden by .git/info/exclude and a same-size rewrite with its time reset; AC-007's checks no hook or script makes .sdlc/.work directly. Why: the round-3 review (H1, H2, M1, M2).
- 2026-11-29 drift scripts/review_report.py hidden_items new_rule  What: guarded_changes decides a hidden folder by what it holds (hidden_items, new_rule by git's line number, watched_inside with content hashes) instead of matching ignore lines by text; review_report.py and state.py make .work through ensure_work_dir. Why: round-3 review H1, H2, M1, M2, L1, L2 (the text match kept missing spellings). Effect: stricter; dependency folders count only through a new .gitignore line.
- 2026-11-29 test-change tests/test_round2_b7.py What: test_todo_closed skips, saying why, when the Base commit isn't in the clone. Why: CI checks out one commit, so git show of the todo file at Base failed there (PR #160's first run).

## Open questions
-
