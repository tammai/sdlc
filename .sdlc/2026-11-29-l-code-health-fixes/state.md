# 2026-11-29-l-code-health-fixes
Status: done
Process: 3
Change: .sdlc/2026-11-29-l-code-health-fixes/change.md   (this feature's record for people)
Track: L   (sized up because: 28 findings across hooks, scripts, CI, tests and docs; parts; footprint: 80 files)
Risk: high   (security review hooks and the shell-command guard (role_guard lexer) are refactored)
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-11-29
Base: 4527858
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: ede3ba7 tree a32cae22127548985c8f4e639c985b73de3fcbf7
Slice: B9   Slice base: 208878d   Slice gates: none
Current: Stage 4 – Ship

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [x] 2 Build
- [x] 3 Review   — the change file's ## Review
- [ ] 4 Ship     — PR: (Learn: knowledge, recurring-defects.md)

## How the build runs
parts in this session, back to back (autopilot here at the user's request)

## Handoff
- evidence for each finding: .sdlc/.work/code-health/2026-11-29.md (lane notes at the end hold file:line per finding)
- the installed plugin (3.17.0) runs state.py/verify.py; the repo's own scripts are what change

## Tasks
1. **B1 llm.py through review_api** — AC-001 AC-002
   - Files: `hooks/llm.py`, `hooks/review_api.py`, `tests/test_code_health_fixes.py`
2. **B2 state and stage helpers** — AC-003 AC-004 AC-005
   - Files: `scripts/state.py`, `scripts/backlog.py`, `hooks/sdlc_layout.py`, `hooks/verify_freshness.py`, `hooks/prove_budget.py`, `hooks/stuck_turn.py`, `hooks/plan_approval.py`, `hooks/trust_anchor.py`, `skills/orchestrator/references/flow.md`, `docs/specs/02-orchestration.md`, `docs/specs/12-control-contract.md`
3. **B3 hot paths** — AC-006 AC-007 AC-008 AC-009 AC-010
   - Files: `hooks/sdlc_review_gate.py`, `hooks/sdlc_layout.py`, `hooks/diffstate.py`, `core/rule_engine.py`, `plugins/sdlc-stepper/hooks/register.tsx`, `plugins/sdlc-stepper/tests/stepper.test.tsx`
4. **B4 CI** — AC-011 AC-012 AC-013
   - Files: `.github/workflows/ci.yml`, `scripts/contracts/v1/test_contracts.py`, `tests/test_contracts_vendor.py`, `tests/test_ci_parity.py`
5. **B5 dead code** — AC-014
   - Files: `hooks/llm.py`, `hooks/security_reminder_hook.py`, `hooks/diffstate.py`, `hooks/gitutil.py`, `hooks/extensibility.py`, `plugins/sdlc-stepper/hooks/desktop.ts`, `plugins/sdlc-stepper/hooks/register.tsx`, `skills/brainstorming/scripts/start-server.sh`, `skills/brainstorming/scripts/server.cjs`, `skills/brainstorming/scripts/helper.js`, `NOTICE.md`
6. **B6 one git runner, config reader, review helpers, small copies** — AC-015 AC-016 AC-017 AC-018 AC-021
   - Files: `hooks/gitutil.py`, `scripts/_git.py`, `hooks/sdlc_scopes.py`, `hooks/security_reminder_hook.py`, `hooks/stop.py`, `hooks/userpromptsubmit.py`, `hooks/pretooluse.py`, `hooks/role_guard.py`, `templates/project/ci/invariants.py`, `scripts/verify.py`, `scripts/ship.py`, `scripts/state.py`
7. **B7 host hook parallel, lex once** — AC-019 AC-020
   - Files: `hosts/hook.py`, `hooks/role_guard.py`
8. **B8 test suite** — AC-022 AC-023
   - Files: `tests/helpers.py`, `tests/test_workbench.py`, `tests/test_doctor.py`, `tests/test_approval.py`, `tests/test_modes.py`
9. **B9 docs** — AC-024 AC-025 AC-026
   - Files: `docs/specs/01-setup-upgrade-eject.md`, `docs/specs/04-verification.md`, `docs/specs/06-guardrails-and-conventions.md`, `docs/specs/08-health-and-status.md`, `docs/specs/11-multi-agent.md`, `docs/specs/13-domain-model.md`, `docs/prd.md`, `docs/runbook.md`, `docs/track-matrix.md`, `docs/wiki/Limitations.md`, `docs/wiki/Everyday-work.md`, `knowledge/gotchas/windows-bash-is-wsl.md`, `skills/orchestrator/SKILL.md`, `CHANGELOG.md`

## Public Surface
- export `sdlc_layout.active_at` — AC-004
- export `gitutil.git_run` — AC-015
- export `sdlc_scopes.repo_config` — AC-016

## Test lock
- `plugins/sdlc-stepper/tests/stepper.test.tsx` sha256:6a92b664e55f358d2b60a987886c13c5be4d619ade6050a0efddb3d836a1c35b
- `tests/test_code_health_fixes_b1.py` sha256:a7cc892813517b34c7d4fa19c4e3a146f85adfc4c6e4c7b11cfadf5752918ca4
- `tests/test_code_health_fixes_b2.py` sha256:931de8ffe5773af4411951a386a5f41d71a042ae5e17f33e20c6f11553cbf1ba
- `tests/test_code_health_fixes_b3.py` sha256:771396ed8e1d53b299b5806d23d056499be1258265bb55568c4434beec80f6ec
- `tests/test_code_health_fixes_b4.py` sha256:eb3ef53b333342a0fb49e300fb62752561d95b3cca800b29b9bda61a152dca2d
- `tests/test_code_health_fixes_b5.py` sha256:8697a413b72872d87ca62225120d662da52ccf1112d3c37c6efca6100ef353b7
- `tests/test_code_health_fixes_b6.py` sha256:a95ff7070351fafaea5fdecaac5381c2206ab77d25da022d4ec5d0e73990041a
- `tests/test_code_health_fixes_b7.py` sha256:6374ebdfef5e349f422dc0ce29a383ea3ea9ff46c092d6774e8b18dad8f3d264
- `tests/test_code_health_fixes_b8.py` sha256:5997b06271d5ff91b64e95a0e08cafa18071eb044f1261e4efffe5bd06181cdc
- `tests/test_code_health_fixes_b9.py` sha256:a9b7fc554bc6a4ed66a8b44a38451471e677109181fae7dda4caefff2c3711a0

## Gate log
- 2026-11-29 autopilot: in this session, at the user's request (solve all 28 findings, carry on between parts)
- 2026-11-29 Stage 1: pass — plan self-approved (L): every CH-1..CH-28 maps to an AC; no open questions; decisions settled by the report and the code; nothing irreversible
- 2026-11-29 Stage 2: pass
- 2026-11-29 review: ran code (L) and security (Risk: high: the security review's prompts, the guards' lexer, every git call), self-chosen: L
- 2026-11-29 Stage 3: fail — security review r1: SEC-1, SEC-2 high
- 2026-11-29 Stage 2: pass
- 2026-11-29 Stage 3: pass — round 2: both PASS; fixing in passing CR2-1 (CHANGELOG) and CR2-2/SEC-6 rest (the gate's exact stage pattern), test first
- 2026-11-29 Stage 2: pass
- 2026-11-29 Stage 3: pass

## Deviations
- 2026-11-29 setup What: sdlc setup none (the plugin's own repo); suite on Python 3.9.6 (no 3.10 here). Why: as in earlier features. Effect: verify runs the AC tests; the suite by hand.
- 2026-11-29 stage_of table_rows row_id What: sdlc_layout.stage_of (with active_at) and backlog.table_rows/row_id, the one stage pattern and the one backlog-table reader. Why: CH-18 and CH-4 (B2). Effect: sdlc_review_gate.py (a B3 file) also takes stage_of, as its stage regex was the seventh copy.
- 2026-11-29 slices What: backlog.slices rewritten on table_rows, same output. Why: CH-4 (B2). Effect: none beyond the shared reader.
- 2026-11-29 test-change plugins/sdlc-stepper/tests/stepper.test.tsx What: the fake file system's default mtime now follows each file's contents. Why: the stepper remembers finished state files by mtime (CH-8); the fake kept a file's mtime fixed across writes, which a real disk never does, so two Define-handover tests saw a stale file.
- 2026-11-29 tests/test_ci_parity.py What: the parity test for AC-013 (manual AC: it passes at Base too); proven by changing one NAMED pattern in the seeded invariants.py, which failed 2 tests, then restoring it. Why: CH-10. Effect: none.
- 2026-11-29 scripts/contracts/v1/test_contracts.py What: left unedited; its TestRunHttpMessages subclass still re-runs TestC4RunHttp's six tests. Why: the folder is vendored byte-identical from product-rebuild (never edited here, MANIFEST-checked). Effect: a ticket for upstream; the suite now runs the file, and the duplicate cp1252 test in tests/test_contracts_vendor.py is gone.
- 2026-11-29 test-change plugins/sdlc-stepper/tests/stepper.test.tsx What: the marks regex and comment drop the unreachable ◌ blocked mark. Why: CH-12 removed the 'blocked' icon state (B5).
- 2026-11-29 NOTICE.md core/rule_engine.py What: NOTICE.md records the vendored patches (the brainstorm companion's removed code; hookify's rule_engine reading a transcript once per run, from B3). Why: patches to vendored files are listed there. Effect: none.
- 2026-11-29 IconState What: the stepper's IconState type loses 'blocked'. Why: phaseState never returns it (CH-12, B5). Effect: none: no caller produced it.
- 2026-11-29 test-change tests/test_code_health_fixes_b6.py What: AC-016's structural check looks for read_repo_json/read_repo_text calls on the config, not any ".sdlc/config.json") text. Why: objects.py names the config as a problem's target, which isn't a read.
- 2026-11-29 test-change tests/test_code_health_fixes_b6.py What: AC-015's scan counts a git list only when it is handed to a call or kept as a command (doctor's table of tool names starts with "git" too), and names the two deliberate shims (gitutil._run_git_on_review_paths needs the OSError E2BIG to split a long command line; get_git_diff reads a diff to a byte cap); AC-018 counts the workbench.json reads (read_repo_json) rather than any WORKBENCH_FILE). Why: the first checks flagged non-commands and every path join.
- 2026-11-29 test-change tests/test_code_health_fixes_b3.py What: AC-006 and AC-008 count git calls at gitq's subprocess.run. Why: B6 routes every hook's git through gitq, so patching each module's own subprocess would count nothing.
- 2026-11-29 hooks/gitq.py hooks/guarded_changes.py hooks/read_only_watch.py hooks/reporesolve.py hooks/session_status.py scripts/brief.py scripts/capabilities.py scripts/code_health.py scripts/context_diet.py scripts/diff_stats.py scripts/doctor.py scripts/objects.py scripts/prune.py scripts/scaffold.py scripts/spec_lock.py text What: hooks/gitq.py (run, text) is the one git runner, and these files' git calls go through it (about 70, each keeping its own contract: raise, None, "", bytes). Why: CH-13 (B6). Effect: every git call runs with core.fsmonitor=false and decodes UTF-8 with replacement; none raises. One mapping kept a fallback exact: diffstate's stash create that git can't run still gives no baseline.
- 2026-11-29 hooks/hookify_run.py evaluate main What: one hookify run (evaluate, main) behind stop.py, userpromptsubmit.py and pretooluse.py. Why: CH-19 (B6); the three were copies. Effect: none: same rules, same output, exit 0 on any error.
- 2026-11-29 repo_config word_end emit What: sdlc_scopes.repo_config (with _committed_config, _anchor_entry, _repos_list), role_guard.word_end, the seeded invariants.py's emit (and app_repos read once per folder). Why: CH-14, CH-20, CH-21 (B6). Effect: verify.py refuses a config that isn't a JSON object (not run:) instead of crashing; the seeded CI script changes, so /sdlc:upgrade brings it.
- 2026-11-29 test-change tests/test_code_health_fixes_b7.py What: AC-020 counts lexes per command and dialect (each at most once) instead of one in all. Why: a here-doc body is a second command, lexed once in its own right.
- 2026-11-29 hosts/hook.py hooks/role_guard.py What: run_scripts runs an event's scripts in threads (each with the old per-script and overall deadlines) and merges in script order; role_guard caches lex per (command, dialect), 64 entries, handing each caller fresh lists. Why: CH-16, CH-17 (B7). Effect: an event takes its slowest script's time; a workbench command is lexed once per dialect.
- 2026-11-29 test-change tests/test_code_health_fixes_b8.py What: AC-023 names the six server-free tests by their real names, matches test_recorded_tests_are_read_only( exactly (a kept test shares the prefix), and counts the CI check's runner by its invariants.py call (another line asserts the generated workflow's text). Why: the first checks named the wrong tests or counted the wrong lines.
- 2026-11-29 test-change plugins/sdlc-stepper/tests/stepper.test.tsx What: the three empty-band tests are one generated test per case, and the engine fallback is withEngineFallback(on), used eight times. Why: CH-26 (B8).
- 2026-11-29 tests/helpers.py tests (B8) What: helpers gains git, git_out, scaffold, write_config (records the approval policy too, which modes' copy left out), ask_user_question and ProjectTestCase.git/write_config; 14 files lose their own git helpers; approval, modes and guards use write_config; approval, guarded_changes and guarded_hardening use ask_user_question; merged or removed with each unique assertion kept: the six repeated deny cases, a test that was a subset of another, Ship's three control-character tests, the read-only recorded-tests test, the forged-answer repeats (test_user_answer keeps the rule), spec_backed_mode's re-red tail (test_test_lock's re_red_at_base), objects' two link tests, CiToolchains on ProjectTestCase, test_code_health_plan/_review folded into test_code_health; doctor builds its set-up repo once per class; six workbench tests moved off the fake API server. Why: CH-22 to CH-26. Effect: 1045 tests, no assertion dropped. Not done, by judgment: the .git/.claude/.sdlc spelling loops (each list holds spellings the other lacks), workbench's pre and pre_hook (they set a different project folder), the round-trip and detached-repo workbench tests rated medium (each still checks something the other doesn't), the vendored contract subclass (upstream).
- 2026-11-29 tests/test_ci_baseline.py tests/test_code_health.py tests/test_code_health_plan.py tests/test_code_health_review.py tests/test_contract_check.py tests/test_definition_of_done.py tests/test_diff_stats.py tests/test_guarded_changes.py tests/test_guarded_hardening.py tests/test_guards.py tests/test_invariants.py tests/test_objects_review.py tests/test_prune.py tests/test_recorded_tests.py tests/test_review_rounds.py tests/test_scaffold.py tests/test_sdlc_review_gate.py tests/test_setup_skill_shell.py tests/test_ship.py tests/test_spec_backed.py tests/test_spec_backed_mode.py tests/test_stack_blueprints.py tests/test_test_lock.py tests/test_trust_anchor.py tests/test_verify.py tests/test_worktree_root.py  What: the test files B8 touched (shared helpers in, their own copies out; repeated tests merged). Why: CH-22 to CH-26 (B8; detail in the tests/helpers.py line above). Effect: no assertion dropped; the suite passes (1045).
- 2026-11-29 test-change tests/test_code_health_fixes_b9.py What: AC-025 reads the diagram's totals in its own form ("Trivial 4, S 15, …" and "Conditional counts: …"), not slash-separated. Why: the first check assumed a format the SVG never used.
- 2026-11-29 docs/diagrams/sdlc_track_matrix.svg docs/specs/rebuild-upgrade/01-shared-contracts.md docs/specs/rebuild-upgrade/03-sdlc.md docs/specs/12-control-contract.md docs/wiki/Limitations.md What: B9's docs beyond its task list (the matrix diagram's totals, the shared-contracts and 03-sdlc specs, the Limitations table filled from the CHANGELOG and spec 11). Why: CH-27, CH-28. Effect: docs only. Left as a ticket: spec 11 says Codex 0.162 was smoke-tested, other records 0.154.0; the repo can't say which is right.
- 2026-11-29 Public Surface What: the surface as built is gitq.run and gitq.text (hooks/gitq.py) and gitutil._git, not gitutil.git_run; sdlc_scopes.repo_config and sdlc_layout.active_at as listed. Why: code review r1 CR-5. Effect: the record now matches the code (the change file's CH-13 decision and AC-017 reworded, the CHANGELOG line too).
- 2026-11-29 test-change tests/test_code_health_fixes_b3.py What: AC-007's header-only test removed; AC-007 is now manual (the header-only read withdrawn). Why: security review r1 SEC-1: reading part of a state file let padding hide an active feature from the guards.
- 2026-11-29 test-change plugins/sdlc-stepper/tests/stepper.test.tsx What: a test that a half-written state file is read again at the same mtime. Why: code review r1 CR-3.
- 2026-11-29 hooks/sdlc_layout.py hooks/sdlc_review_gate.py hooks/gitq.py hooks/read_only_watch.py plugins/sdlc-stepper/hooks/register.tsx What: review r1 fixes: active() reads each state file whole again (SEC-1); _touched reads diff-tree -z (SEC-2 = CR-1); the review gate's stage needs a case-sensitive Current: line as before (SEC-6); gitq refuses an empty folder (CR-2); the watch reads a git that didn't run as unreadable (CR-4); the stepper never remembers a file that didn't parse (CR-3). Why: code and security reviews r1. Effect: CH-3's header-only speed-up is withdrawn (a ticket: a per-process cache).
- 2026-11-29 tests/test_code_health_fixes_review.py What: the review round 1 fixes' tests (a padded state file, a quoted feature folder, an empty git folder, a git that can't run for the watch). Why: SEC-1, SEC-2/CR-1, CR-2, CR-4. Effect: none beyond those fixes.
- 2026-11-29 stage_of What: stage_of(text, exact=True) is the commit-review gate's old case-sensitive pattern; the gate uses it. Why: security r2 SEC-6 rest and code r2 CR2-2 (low): a lowercase variant could defer a Build commit where it was reviewed before. Effect: the gate reads the stage exactly as at Base.

## Open questions
-
