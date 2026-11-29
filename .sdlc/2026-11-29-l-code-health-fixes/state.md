# 2026-11-29-l-code-health-fixes
Status: active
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
Verified: 4871bea tree ed5059bc34a79432924eba3e1b6e095f0ab2f774
Slice: B5   Slice base: 4871bea   Slice gates: none
Current: Stage 2 – Build

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [ ] 2 Build
- [ ] 3 Review   — the change file's ## Review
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

## Gate log
- 2026-11-29 autopilot: in this session, at the user's request (solve all 28 findings, carry on between parts)
- 2026-11-29 Stage 1: pass — plan self-approved (L): every CH-1..CH-28 maps to an AC; no open questions; decisions settled by the report and the code; nothing irreversible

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

## Open questions
-
