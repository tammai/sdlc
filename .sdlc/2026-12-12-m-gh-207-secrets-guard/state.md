# 2026-12-12-m-gh-207-secrets-guard
Status: done
Process: 3
Change: .sdlc/2026-12-12-m-gh-207-secrets-guard/change.md   (this feature's record for people)
Track: M   (sized up because: —; footprint: 9 files)
Risk: high   (secrets: a guard that keeps secrets files out of chat)
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-12-12
Base: 4f17e40
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: 4f17e40 tree 8a1200d683dc9df99bfaba467a331f22f40fe12c
Current: Stage 4 – Ship

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [x] 2 Build
- [x] 3 Review   — the change file's ## Review
- [ ] 4 Ship     — PR: (Learn: knowledge, recurring-defects.md)

## How the build runs
inline: this session builds it, one part

## Handoff
- lexer: hooks/role_guard.py lex() (line 352), PREFIXES/KEYWORDS/SHELLS constants at 215-322
- pretooluse.py main(): read-only guard runs before the advisory check; the secrets guard goes there too; Read/Grep return after it, before hookify
- tests/test_workbench.py:326 asserts pretooluse.py's matcher set: add Read and Grep
- setup none in this plugin repo: prior features ran without it

## Tasks
1. **Secrets guard hook** — AC-001 AC-002 AC-003 AC-004 AC-005 AC-006 AC-007 AC-008
   - Files: `hooks/secrets_guard.py`, `hooks/pretooluse.py`
2. **Wiring** — AC-009
   - Files: `hooks/hooks.json`, `tests/test_workbench.py`
3. **Tests** — AC-001 AC-002 AC-003 AC-004 AC-005 AC-006 AC-007 AC-008 AC-009 AC-010
   - Files: `tests/test_secrets_guard.py`
4. **Rule and docs** — AC-010
   - Files: `templates/project/rules/sdlc.md`, `templates/project/advisory/sdlc.md`, `docs/wiki/Hooks.md`, `CHANGELOG.md`, `README.md`

## Public Surface
- none

## Test lock
- `tests/test_secrets_guard.py` sha256:c97793629d7eb98f9aa9b4132152ac0c8bee1f84251af920a6d77b013209e064

## Gate log
- 2026-12-12 Stage 1: pass — high-risk M plan approved by the owner in the coordinator session (Approve plan: Approve), relayed as msg_a3e583c4163d
- 2026-12-12 Stage 2: pass
- 2026-12-12 Stage 3: fail — review r1: security FAIL S1-S4, code FAIL C1-C11; fixing all bugs, S6 a ticket
- 2026-12-12 Stage 2: pass
- 2026-12-12 Stage 3: fail — review r2: code PASS, security FAIL H1 (gitignore-style ** and brace globs); coordinator delegated the Review cap decision: one more fix round with one shared glob matcher
- 2026-12-12 Stage 2: pass
- 2026-12-12 Stage 3: pass — review r3: security PASS; fixing its local medium bugs G1 G4 G6 G10 and G15 test first, closed by verify without another round; G5 G7 G8 G12 G13 tickets
- 2026-12-12 Stage 2: pass
- 2026-12-12 Stage 3: pass

## Deviations
- 2026-12-12 What: run with setup none. Why: this plugin repo has no .sdlc/config.json; every earlier feature here ran the same way. Effect: config-driven checks use defaults.
- 2026-12-12 docs/specs/06-guardrails-and-conventions.md, docs/adr/0030-modes-and-skips.md, CONTRIBUTING.md, docs/runbook.md, hosts/hook.py What: the guard named in the guardrails spec (GRD-FR-023, Known gaps), ADR 0030's advisory exceptions, the layout tree, the runbook area table and hook.py's docstring. Why: the stale-docs audit. Effect: docs only.
- 2026-12-12 hooks/secrets_guard.py, hooks/pretooluse.py What: new module-level functions command_problem, is_secret, problem, secrets_under (secrets_guard.py) and secrets_read (pretooluse.py). Why: the guard's internals, called only by pretooluse.py and its tests; no other code or project imports them. Effect: none outside the hook.
- 2026-12-12 tests/test_secrets_guard_r1.py What: a second test file for review round 1's cases (security S1-S4, S7-S9; code C1-C11). Why: the AC test file is locked; new cases go in a new file. Effect: tests only.
- 2026-12-12 tests/test_secrets_guard_r2.py, tests/test_secrets_guard_r1.py, .sdlc/todo.md What: round 2's cases in a new test file; one r1 case (find -exec grep -l) moved to -n since grep -l prints only names (M2); review tickets and the owner's git-listing todo filed. Why: review round 2 and the owner's round-3 decision. Effect: tests and todo only.
- 2026-12-12 tests/test_secrets_guard_r3.py, tests/test_secrets_guard_r2.py What: round 3's cases in a new test file; r2's walk-cap test now expects the reworded reason (G15). Why: security review round 3's medium bugs, fixed test first without another round. Effect: tests only.

## Open questions
-
