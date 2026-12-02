# 2026-12-02-m-gh-179-review-convergence
Status: done
Process: 3
Change: .sdlc/2026-12-02-m-gh-179-review-convergence/change.md   (this feature's record for people)
Track: M   (sized up because: 5 proposals across hook, scripts, orchestrator references and docs; footprint: 30 files)
Risk: low
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-12-02
Base: dfb0e77
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: dfb0e77 tree 93a435b8f889703ec3c19db1a69624126effdc04
Current: Stage 4 – Ship

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [x] 2 Build
- [x] 3 Review   — the change file's ## Review
- [ ] 4 Ship     — PR: (Learn: knowledge, recurring-defects.md)

## How the build runs
inline: this session builds it, one part

## Handoff
- review_report.py write(): 'earlier' lists this agent's reports; refuse code-reviewer when non-empty
- review_rounds.configured() validates typed/scaffold input (strict); config reads go through cap_in/config_cap/cap_for and scaffold settings row

## Tasks
1. **Round 2+ runs sdlc:code-reviewer** — AC-001 AC-002
   - Files: `scripts/review_report.py`, `skills/orchestrator/references/flow.md`, `skills/orchestrator/references/s-track.md`, `skills/orchestrator/references/review-brief.md`, `agents/code-reviewer.md`, `tests/test_review_report.py`, `tests/test_review_convergence.py`
2. **Cut scope at the cap** — AC-003
   - Files: `hooks/review_rounds.py`, `skills/orchestrator/references/flow.md`, `skills/orchestrator/references/s-track.md`, `knowledge/gotchas/text-guards-dont-converge.md`
3. **Guard threat model and Define check** — AC-004 AC-005
   - Files: `skills/orchestrator/references/review-brief.md`, `skills/orchestrator/references/flow.md`, `skills/orchestrator/references/s-track.md`
4. **Range 2 to 3, 4-9 clamp to 3** — AC-006 AC-007 AC-008
   - Files: `hooks/review_rounds.py`, `scripts/scaffold.py`, `tests/test_review_rounds.py`, `tests/test_scaffold.py`, `tests/test_settings_menu_r1.py`
5. **Docs** — AC-002
   - Files: `docs/adr/0023-two-review-rounds.md`, `docs/adr/0029-configurable-review-round-cap.md`, `docs/adr/README.md`, `docs/specs/03-scope-and-review.md`, `docs/specs/01-setup-upgrade-eject.md`, `docs/track-matrix.md`, `docs/runbook.md`, `docs/wiki/Troubleshooting.md`, `docs/wiki/Hooks.md`, `docs/wiki/Commands.md`, `docs/wiki/Project-setup.md`, `docs/wiki/Review.md`, `docs/wiki/Everyday-work.md`, `docs/wiki/Configuration.md`, `docs/diagrams/sdlc_setup_phase.svg`, `skills/setting-up-projects/SKILL.md`, `CHANGELOG.md`

## Public Surface
- config `review_rounds` — AC-006

## Test lock
- `tests/test_review_convergence.py` sha256:42eea0283264bdc6f08c939e7afd6b928862b230becce972d97d2b8eb9d27792

## Gate log
- 2026-12-02 Stage 1: pass — plan not stopped for approval: low-risk M; range top 3 chosen by the user
- 2026-12-02 Stage 2: pass
- 2026-12-02 review: ran code (Public Surface: config review_rounds), not asked: low risk
- 2026-12-02 Stage 3: fail — review r1: C1 C2 high, C3 C4 bugs, C5 in passing
- 2026-12-02 Stage 2: pass
- 2026-12-02 Stage 3: fail — review r2: R2-C1 high; user chose one more fix round
- 2026-12-02 Stage 2: pass
- 2026-12-02 Stage 3: pass — review r3 PASS; R3-1 medium bug fixed test first without another round, R3-2 R3-3 low in passing
- 2026-12-02 Stage 2: pass
- 2026-12-02 Stage 3: pass

## Deviations
- 2026-12-02 setup What: sdlc setup none (the plugin's own repo). Why: as in earlier features. Effect: verify runs the AC tests; the suite by hand on Python 3.10.
- 2026-12-02 test-change tests/test_review_convergence.py What: held_feature() no longer rewrites an existing state file. Why: it overwrote AC-007's Base: line, so the test never saw the committed config (a test bug, not a weakened check). Effect: re-red at Base.
- 2026-12-02 docs What: also docs/prd.md, docs/specs/02-orchestration.md, docs/specs/11-multi-agent.md, tests/test_review_report.py (in task 1), CHANGELOG. agents/code-reviewer.md left as is (it already defers to the brief's Round 2 section). Why: stale-docs audit. Effect: none on behaviour.
- 2026-12-02 from_config What: a new function in hooks/review_rounds.py, read by scripts/scaffold.py, that reads a stored review_rounds value with 4 to 9 counted as 3. Why: configured() stays the strict check for typed and scaffold input. Effect: internal to the plugin; no public surface.
- 2026-12-02 tests/test_settings_menu.py What: an override test set review_rounds 4; now 3. Why: 4 is above the new top and counts as 3. Effect: same check, in range.
- 2026-12-02 test-change tests/test_review_convergence.py What: the hook runs with sys.executable and PYTHONUTF8=1. Why: review r1 C5, .claude/rules/tests.md. Effect: same checks; re-red at Base.
- 2026-12-02 review r1 What: commands/setup.md (C1 menu offers 2 or 3, C3 clamped value named, C4 higher number only below 3), tests/test_review_convergence_r1.py (their tests), docs/wiki/Troubleshooting.md and docs/wiki/Review.md (C4), flow.md and s-track.md (C2 cut ACs move to Out of scope), scripts/scaffold.py docstring (C3). Why: round-1 findings. Effect: docs match the 2-to-3 range and Cut scope passes verify.
- 2026-12-02 hosts/skills/setup/SKILL.md What: rebuilt by hosts.py build from commands/setup.md. Why: the host copy must match its source (test_code_health). Effect: Codex, Cursor and Antigravity get the same setup text.
- 2026-12-02 review r2 What: flow.md and s-track.md Cut scope steps now remove a cut AC's id from the change file and name the cut by behaviour; tests/test_review_convergence_r2.py runs verify.py on such a record. Why: R2-C1, verify.py reads every AC id in the change file. Effect: docs only; verify.py unchanged.
- 2026-12-02 review r3 What: flow.md and s-track.md Cut scope steps write one deviation per cut task with What/Why/Effect, keep cut ids out of ## Review too, and re-red surviving ACs in an edited locked test; tests/test_review_convergence_r2.py covers the cut task's drift. Why: R3-1 (medium bug), R3-2, R3-3. Effect: docs only.

## Open questions
-
