# 2026-12-01-l-separated-workbench
Status: done
Process: 3
Change: .sdlc/2026-12-01-l-separated-workbench/change.md   (this feature's record for people)
Track: L   (sized up because: a new setup layout across setup, scopes, state, verify, ship, doctor and the session hook; footprint: 16 files)
Risk: low
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-12-01
Base: aa26392
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: aa26392 tree 7f198cf38b231b368af63674a3e76f4491a81e3f
Current: Stage 4 – Ship

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [x] 2 Build
- [x] 3 Review   — the change file's ## Review
- [ ] 4 Ship     — PR: (Learn: knowledge, recurring-defects.md)

## How the build runs
inline: this session builds it, one part

## Handoff
- the seam: sdlc_scopes.scopes prefixes scope paths with the codebase folder (hooks/sdlc_scopes.py:37); scaffold.verify_plan root step (scripts/scaffold.py:1706)
- workbench_scopes (hooks/sdlc_scopes.py:794) feeds the freshness hook (hooks/verify_freshness.py:181): give it the codebase's scopes
- state.py record_repo names the app branch after the workbench branch (scripts/state.py:651); apply branch_pattern there for the separated repo only
- ship.py: check_repos (scripts/ship.py:573) refuses before anything moves; ship_repos (:606) writes each message and PR body
- SKILL.md is 19982 of 20000 characters: trim to fit the one new line

## Tasks
1. **Scopes, config and the separated command** — AC-001 AC-002 AC-008
   - Files: `hooks/sdlc_scopes.py`, `scripts/scaffold.py`, `scripts/verify.py`
2. **Branch pattern** — AC-003
   - Files: `scripts/state.py`
3. **Ship: neutral codebase commit and PR, plugin-file refusal** — AC-004 AC-005
   - Files: `scripts/ship.py`
4. **Doctor and session status** — AC-006 AC-007
   - Files: `scripts/doctor.py`, `hooks/session_status.py`
5. **Setup skill and docs** — AC-009
   - Files: `skills/setting-up-projects/SKILL.md`, `skills/setting-up-projects/references/separated.md`, `docs/adr/0034-separated-layout.md`, `docs/adr/README.md`, `docs/specs/01-setup-upgrade-eject.md`, `docs/wiki/Configuration.md`, `docs/wiki/Project-setup.md`, `CHANGELOG.md`, `CONTRIBUTING.md`
6. **Tests** — AC-001 AC-002 AC-003 AC-004 AC-005 AC-006 AC-007 AC-008 AC-009
   - Files: `tests/test_separated.py`

## Public Surface
- command `scaffold.py separated` — AC-001
- config `separated` — AC-001
- config `branch_pattern` — AC-003

## Test lock
- `tests/test_separated.py` sha256:7a5f7e1673f5add9b6989aca1eaf141a58d773b2612e071ffd59e6ed24f5cc6a

## Gate log
- 2026-12-01 Stage 1: pass — plan self-approved (L): every request point (separated option, nothing in the codebase, one codebase of any shape, nested, setup question, teammates' hooks skipped, private remote, branch pattern, ship opens the PR) maps to an AC or a decision; no open questions; decisions settled by the user's answers and ADR 0034; nothing irreversible
- 2026-12-01 Stage 2: pass
- 2026-12-01 review: ran code (L, Public Surface) and security (config and workbench.json values reach branch names, paths and git), self-chosen: L
- 2026-12-01 Stage 3: fail — code review r1 CR-01..CR-09 (CR-10..CR-13 fixed too); security r1 S-1 (same root cause as CR-09); S-3 fixed in passing; S-2 a ticket
- 2026-12-01 Stage 2: pass
- 2026-12-01 Stage 3: round 2 closing checks passed (code r2, security r2); mediums CR2-01, CR2-02 fixed now, test first, closed by verify without another round
- 2026-12-01 Stage 2: pass
- 2026-12-01 Stage 3: pass

## Deviations
- 2026-12-01 setup What: went on with sdlc setup none (no .sdlc/config.json). Why: this repo is the plugin itself and runs its features this way. Effect: verify runs only the AC tests; the full suite runs by hand on Python 3.10.
- 2026-12-01 test-change tests/test_separated.py What: AC-002's test expected no root step beside packages and a contract ok without the required commands, and committed an unchanged config. Why: the root test beside packages runs by design (SET-FR-017), contract ok needs all five commands, and the commit had nothing to commit; the assertions now check the codebase folder itself. Effect: same behaviour proved, no weakening.
- 2026-12-01 branch_name cmd_separated code_root inside neutral_body plugin_files plugin_owned status_line What: new and changed functions the plan's tasks name only by file (sdlc_scopes.code_root/separated/branch_name/plugin_owned/plugin_files, scaffold.cmd_separated, ship.neutral_body, session_status.inside and status_line's cwd). Why: they are the tasks' implementation; only scaffold.py separated and the two config keys are public surface. Effect: none.
- 2026-12-01 hooks/trust_anchor.py hooks/verify_freshness.py tests/test_separated_r1.py check_new_entry codebase_files codebase_problem What: review round 1 fixes: the trust anchor watches separated and branch_pattern (CR-10); the freshness hook looks up the codebase by repo name, takes its tree at the codebase top, gives its root test to its packages and routes unowned codebase files to them (CR-04); sdlc_scopes.codebase_problem is the one check before commands run (CR-09, S-1); scaffold.check_new_entry and _add_repo shared by workbench add and separated (CR-01, CR-14); ship.codebase_files lists additions only, unfiltered (CR-03); their tests in tests/test_separated_r1.py. Why: code review r1 and security r1. Effect: none beyond the findings' fixes.
- 2026-12-01 tests/test_separated_r2.py What: review round 2 mediums: the freshness Stop path names a codebase package's changes from the workbench once and keeps only its own (CR2-01); codebase_problem reports a codebase that is listed but not cloned (CR2-02); separated.md says how to set the real remote after greenfield's placeholder URL (CR2-03); cmd_separated's duplicate entry check dropped. Why: code review r2, security r2. Effect: none beyond the fixes.

## Open questions
-
