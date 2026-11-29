# 2026-11-29-l-health-check
Status: done
Process: 3
Change: .sdlc/2026-11-29-l-health-check/change.md   (this feature's record for people)
Track: L   (sized up because: a new command, agent and script; design was open (interview); footprint: 12 files)
Risk: low
Top model: opus   (fable only if the user chose it)
Commands: test: (none recorded)
Started: 2026-11-29
Base: 11b96e9
Owner: tammai.it@gmail.com
Tool: claude-code
Verified: 11b96e9 tree 8644a7b0ca6becf25f41000945a7ca9bbb1a18d6
Current: Stage 4 – Ship

## Stages
- [x] 1 Define   — the change file, the plan sections below
- [x] 2 Build
- [x] 3 Review   — the change file's ## Review
- [ ] 4 Ship     — PR: (Learn: knowledge, recurring-defects.md)

## How the build runs
inline: one part, this session

## Handoff
- reuse scaffold.repo_text / inside_repo (scripts/scaffold.py:138, :1947) for every repo read: links out of the repo are refused there
- doctor.repo_files (scripts/doctor.py:162) is the git ls-files / walk pattern to follow; doctor.knowledge_links (scripts/doctor.py:59) parses Markdown link targets
- hosts.py builds hosts/skills/<cmd>/SKILL.md from commands/ and hosts/cursor/agents/<agent>.md from agents/: run `python3 scripts/hosts.py build` after adding the command and agent
- name decided: /sdlc:code-health (user, plan check); the feature keeps its name 2026-11-29-l-health-check

## Tasks
1. **Scan script: lanes, sizes, chunk plan, duplicate and stale-reference leads, ignore entries, last report** — AC-001 AC-002 AC-003 AC-004 AC-005 AC-006 AC-007 AC-008
   - Files: `scripts/code_health.py`, `tests/test_code_health.py`
2. **Command, agent and the setup offer** — AC-009 AC-010 AC-012
   - Files: `commands/code-health.md`, `agents/code-health-auditor.md`, `skills/setting-up-projects/references/brownfield.md`, `skills/setting-up-projects/SKILL.md`
3. **Host copies** — AC-011
   - Files: `hosts/skills/code-health/SKILL.md`, `hosts/cursor/agents/code-health-auditor.md`
4. **Docs** — AC-009
   - Files: `README.md`, `docs/wiki/Commands.md`, `docs/wiki/Skills-and-agents.md`, `docs/wiki/_Sidebar.md`, `docs/wiki/Code-health.md`, `docs/specs/08-health-and-status.md`, `docs/prd.md`, `CHANGELOG.md`, `CONTRIBUTING.md`

## Public Surface
- command /sdlc:code-health — AC-009

## Test lock
- `tests/test_code_health.py` sha256:51317cf61256ec32df0097b631649352dcc059c68c696e878af10852fa7925d2

## Gate log
- 2026-11-29 Stage 1: pass — plan approved by the user (Approve), then changed at their request: name code-health, dead code, memory between runs, doctor run, setup offer
- 2026-11-29 Stage 2: pass
- 2026-11-29 review: ran code (L, Public Surface) and security (repo paths and committed doc text reach file paths), self-chosen: L
- 2026-11-29 Stage 3: fail — code review r1: CR-1..CR-5, CR-8, CR-9 to fix
- 2026-11-29 Stage 2: pass
- 2026-11-29 Stage 3: fail — review cap: the user chose one more fix round (security r2 R2-1, R2-2 high; R2-3, R2-4 medium; code r2 R2-1, R2-2)
- 2026-11-29 Stage 2: pass
- 2026-11-29 Stage 3: pass — r3 mediums fixed test first, no further round: code r3 R3-1/R3-2, security r3 R3-1
- 2026-11-29 Stage 2: pass
- 2026-11-29 Stage 3: pass

## Deviations
- 2026-11-29 setup What: went on with sdlc setup none (no .sdlc/config.json). Why: this repo is the plugin itself and runs its features this way. Effect: verify runs only the AC tests; the full suite is run by hand (Python 3.9.6 here, no 3.10 installed).
- 2026-11-29 tests/test_code_health_plan.py What: a second test file for three changes made after running the scan on this repo: the lanes take turns under the agent cap (code had taken all 8 slots), chunks fill before the next starts, and a backticked path counts only when its folder exists and git doesn't ignore it (337 leads were mostly other repos' paths). Why: the locked test file can't change without a fresh red; a new file is free. Effect: behaviour beyond the ACs is tested, ACs unchanged.
- 2026-11-29 candidates chunks duplicates git_ignored ignore_entries lanes_of last_report list_files main match plan read_text scan scope stale_refs to_markdown tokens What: the module-level functions of scripts/code_health.py, a new script. Why: the scan task's own helpers; the script is run as a command, nothing imports them. Effect: none beyond the declared command.
- 2026-11-29 skills/setting-up-projects/SKILL.md What: left unchanged; the setup offer lives in references/brownfield.md only, as a line in the report, not a recorded step. Why: SKILL.md is at the 20,000-character limit and a recorded step would need scaffold changes. Effect: the offer comes after finalize, outside step tracking.
- 2026-11-29 review agents What: reviews ran as general-purpose agents on opus given the sdlc:code-reviewer brief, not sdlc:code-reviewer. Why: the sdlc agent types weren't loaded in this session after it restarted. Effect: same brief, model and report files; the reviewer could also write, and was told not to touch anything but its report.
- 2026-11-29 tests/test_code_health_review.py git writes duplicate_leads What: review r1 fixes and their tests: every report, ignore file and write place checked where its links lead (writes.refused), relpath on another drive refused, a scope link refused, git -z and core.fsmonitor=false, a non-regular file and a read past 1 MB refused, duplicate leads grouped per block with a line budget, stale leads capped at 100, check-ignore one at a time when a batch fails, a missing root refused, git_error reported, the auditor without Bash and given not_read, quoted scope paths, the setup report naming the offer. Why: code review r1 CR-1..CR-13 and security review r1 SEC-1..SEC-7, X-1, SEC-8, SEC-10, SEC-11. Effect: new functions git(), writes(), duplicate_leads(); setting-up-projects/SKILL.md reworded three hard-stop phrases to stay under the 20,000-character limit.
- 2026-11-29 through_link What: review r2 fixes: the scan names this run's report file (writes.report, a name nothing holds, dangling links included), lists every link in the repo (links) for the agents, refuses the report folder and the ignore file when they are or sit under any link (through_link), drops paths through a link before git check-ignore and caps its one-by-one fallback at 50. Why: code review r2 R2-1, R2-2 and security review r2 R2-1..R2-4; the user chose one more fix round at the review cap. Effect: new function through_link(); writes() and last_report() stricter.
- 2026-11-29 repo_links What: links come from a walk that skips only .git (git-ignored links, submodules, nested repos and node_modules included), capped at 10,000; a report folder that is a plain file is refused. Why: code review r3 R3-1, R3-2 and security review r3 R3-1 (mediums, fixed without another round). Effect: new function repo_links().

## Open questions
-
