# Code health: a whole-codebase audit for waste, duplication, dead code and stale rules

## Why

**Request (verbatim):** "start implement health-check skill" — then, asked what the skill should be: "the skill will audit codebase to find the bad, not good, inefficient, etc then report to user and propose a optimization actions, interview me to brandstorming the full idea"

**What it's for (the user, at the plan check):** "when agents mantainant the codebase for the longtime, it never do a full codebase review to optimize and find issues". Every review sdlc runs is scoped to one change's diff, so what spreads across the codebase over many changes (the same logic added again in another folder, tests that pile up, CI that grows a job per feature, code nothing calls any more, rules and docs edited a line at a time) is never looked at as a whole. This command is that periodic whole-codebase review, meant to be run again and again.

It reports each finding with its evidence and proposes the action that fixes it, ranked so the cheapest big wins come first. Nothing in sdlc covers this today: `/sdlc:doctor` checks the install and setup, not the code; bug-hunter's `/hunt` and `/audit` find provable bugs and security or PII problems; `/simplify` and the review agents look only at a diff; `/sdlc:knowledge-audit` checks where knowledge lives and its size, not whether it's still true.

**The user's words:**
- What made them want it: "duplicated logic and slow N+1 queries everywhere, duplicated tests, repeat tests multiple time unneccesary, ci not optimized, wasted CI minutes, rules overwrite has leftover from old rule", and "one more case is knowledge is stale".
- Evidence: "no need [to measure], just scan codebase and reasoning on problems".
- After the report (asked; answered "ok go ahead"): the agent's call, below.
- Name: `/sdlc:code-health` (picked over `health-check`, which `/sdlc:doctor` is already called).
- Kept from the proposals: a dead-code area and memory between runs; added by the user: "also trigger doctor to check the sdlc health too".

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| Eight areas: (1) duplicated logic, (2) slow data access (N+1, a query or fetch in a loop, the same expensive work repeated per call), (3) duplicated tests, (4) tests run more than needed (the same suite twice in a pipeline, setup repeated that could be shared), (5) CI waste (no cache, serial jobs that could run in parallel, no path filters, a matrix wider than needed, work rerun in several jobs), (6) leftovers of a replaced rule (old wording or a setting that contradicts the new one in CLAUDE.md, `.claude/rules`, lint config or docs), (7) stale knowledge (CLAUDE.md, rules, `knowledge/`, README, sdlc's own records naming a file, function, command or flag that is gone, or describing behaviour that changed; a todo already done), (8) dead code (files, exports, flags and config nothing uses) | bugs, security, PII, style nits | the user's list plus the dead-code proposal they kept; bugs and security belong to `/hunt` and `/audit`, style to linters |
| Read and reason only: no app run, no query counting, no CI API calls | measuring (query counts from tests, `gh run` timings) | the user: "just scan codebase and reasoning"; works on any repo, cheap, read-only |
| A command `/sdlc:code-health [path …]` (procedure in `commands/code-health.md`; Codex and Antigravity get it as a skill through `hosts.py`), a read-only script `scripts/code_health.py` for the facts, and one agent `agents/code-health-auditor.md` dispatched once per planned chunk | a model-invoked skill under `skills/` | a full-repo audit costs real tokens, so it runs only when the user types it, as `/hunt` does; doctor, prune and context-diet are commands for the same reason |
| The script sorts the files in scope into four lanes: **code** (areas 1, 2, 8), **tests** (3, 4: test files and test config), **ci** (4, 5: `.github/workflows`, `.gitlab-ci.yml`, `.circleci/`, `azure-pipelines.yml`, `Jenkinsfile`, `bitbucket-pipelines.yml`, and the build files CI calls into: `package.json`, `Makefile`, `tox.ini`, `noxfile.py`, `pyproject.toml`, `Taskfile.yml`, `justfile`), **knowledge** (6, 7: CLAUDE.md, AGENTS.md, `.claude/rules/`, `knowledge/`, README, `docs/**/*.md`, lint and type config, and the `.sdlc/` records: `todo.md`, `recurring-defects.md`, `baseline.md`, `constitution.md`) | one agent for everything; one agent per area | lanes group areas that read the same files, so each file is read once per lane; a file CI calls into is read by the ci lane as well as its own |
| The script prints each lane's files, size and estimated tokens (chars/4) and the agent plan; the code lane splits by top folder into chunks of about 120k tokens; at most 8 agents in all, and past that it says to narrow with a path | no estimate; no cap | the user sees the cost and says go before any agent starts, as `/hunt` does |
| The script finds **duplicate-block leads** over every file in scope, whatever lane or chunk: runs of 6 or more identical lines (whitespace trimmed, blank and brace-only lines dropped) in two or more places, largest first, at most 50 | leaving duplication to the agents | an agent sees only its chunk, so logic copied between folders would be missed; hashing lines is free and language-agnostic |
| The script finds **stale-reference leads**: each backticked path or Markdown link in a knowledge file that names a repo path which doesn't exist, as `file:line` | leaving all of area 7 to the agent | a missing path is a fact a script finds for free; the agent judges the rest (changed behaviour, contradictions) |
| **Doctor runs too:** the command runs `doctor.py --format md` alongside the scan (no agent, no cost) and puts its ❌ and ⚠️ rows in the report's "sdlc setup" section | a separate step the user must remember | the user asked; it's free and makes one command the whole health picture |
| **Memory between runs:** `.sdlc/code-health-ignore.md` (committed, so the team shares it) holds dismissed findings, one line each, `- <area> · <path> · <title> — <reason> (YYYY-MM-DD)`; the script prints its entries and the path of the last report; agents skip a finding an entry matches (same area and path, same problem); the report marks each finding `new`, `still open` (in the last report) and lists the last report's findings that are `gone` | no memory | run monthly, the same list would come back each time; dismissals belong to the team, so the file is committed, while reports are snapshots |
| Agents run on `sonnet`, effort high | `opus` | standard work per the plugin's model tiers; the router's top-tier rule covers reviews of a change, not this |
| Each finding: id, area, `path:line` evidence, what's wrong, what it costs (time, minutes, confusion), the proposed action, effort S/M/L, confidence high/medium; a low-confidence guess is dropped, not reported | unranked list; reporting guesses | without measurement, evidence and confidence are what make a finding trustworthy |
| The command merges the agents' findings (one finding per root cause), ranks them by impact over effort, shows the top of the list in the session and writes the whole report to `.sdlc/.work/code-health/<YYYY-MM-DD>.md` when `.sdlc/` exists (else the session only) | a committed report | a snapshot goes stale; `.work/` is git-ignored |
| After the report the user picks: each picked finding becomes a todo line (`sdlc:todo`) or, when bigger than a one-file fix, a suggested `/sdlc:start <finding>` line; each dismissed one becomes an ignore line with the user's reason. Those are the command's only writes besides the report; it never edits code | fixing in place | every fix then goes through the test-first flow |
| Brownfield `/sdlc:setup` ends with an optional step offering a first `/sdlc:code-health` run (cost shown, the user's yes needed, as any run); its report is the baseline later runs compare against. Setup's own `audit` step is unchanged: it seeds knowledge once, code-health later checks that knowledge is still true | folding code-health into setup's audit | the user asked how the two relate and chose the offer; the audits answer different questions (what the codebase knows vs what it wastes) |
| Works in a repo without sdlc set up, and outside git (a folder walk that skips `.git`, `node_modules`, `vendor`, `dist`, `build`, `.venv`, `target`) | requiring `/sdlc:setup` | doctor and context-diet work there too; the audit is most useful before adopting sdlc |

**Proposals not asked for:** none left: the dead-code area and memory between runs were proposals; the user kept both.

## Acceptance criteria

- **AC-001** Given a repo with source, test, CI workflow, build and knowledge files, when `code_health.py --format json` runs, then each file lands in its lane (a build file CI calls into in ci as well), and each lane reports its file count, bytes and estimated tokens.
- **AC-002** Given paths on the command line, when the scan runs, then only files under those paths are listed; a path outside the repo, or one reached through a link that leads out of it, is refused with `not run: <path> …` and exit 2, never a traceback.
- **AC-003** Given a code lane larger than one chunk's budget, when the scan runs, then the plan splits it by top folder into chunks within the budget, the total agent count never passes 8, and when it would, the plan says so and names the path argument to narrow it.
- **AC-004** Given the same 6-line block in files under two different top folders, when the scan runs, then it is one duplicate-block lead naming both `file:line` ranges; a block repeated under 6 lines, or made of blank and brace-only lines, is not.
- **AC-005** Given a knowledge file naming a repo path that doesn't exist (in backticks or a Markdown link), when the scan runs, then that `file:line` and the missing path are a stale-reference lead; a path that exists, a URL and a bare anchor are not.
- **AC-006** Given a knowledge file that is a link out of the repo, or a file that isn't text, when the scan runs, then it isn't read (it's listed as not read, with why), and no text from outside the repo reaches the output.
- **AC-007** Given a folder that isn't a git repo, when the scan runs, then it walks the folder, skipping `.git`, `node_modules`, `vendor`, `dist`, `build`, `.venv` and `target`, and still reports the lanes.
- **AC-008** Given `.sdlc/code-health-ignore.md` with entries and an earlier report in `.sdlc/.work/code-health/`, when the scan runs, then it prints the parsed entries and the newest report's path; a malformed line is reported as skipped, not a crash, and a missing file means no entries.
- **AC-009** Given the command file, when an agent follows it, then it runs doctor and the scan, shows the cost and agent plan and waits for the user's go before dispatching, dispatches one `code-health-auditor` per planned agent with its files and leads, marks findings new, still open or gone, writes only the report, todo lines and ignore lines the user picks, and never edits code.
- **AC-010** Given the agent file, then it names the eight areas, requires `path:line` evidence, a cost, an action, an effort and a confidence per finding, drops low-confidence guesses, skips findings an ignore entry matches, and leaves bugs, security and style to the tools that own them.
- **AC-011** Given the Claude Code sources, when `hosts.py check` runs, then the Codex, Cursor and Antigravity copies of the new command and agent exist and are current.
- **AC-012** Given brownfield setup's reference, when setup reaches its end, then it offers a first `/sdlc:code-health` run as an optional step that needs the user's yes, and never runs it unasked.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_code_health.py › CodeHealthScanTest.test_files_sorted_into_lanes_with_sizes | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_files_sorted_into_lanes_with_sizes` |
| AC-002 | tests/test_code_health.py › CodeHealthScanTest.test_paths_narrow_scope_and_outside_paths_are_refused | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_paths_narrow_scope_and_outside_paths_are_refused` |
| AC-003 | tests/test_code_health.py › CodeHealthScanTest.test_large_code_lane_splits_and_agents_are_capped | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_large_code_lane_splits_and_agents_are_capped` |
| AC-004 | tests/test_code_health.py › CodeHealthScanTest.test_duplicate_blocks_across_folders_are_leads | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_duplicate_blocks_across_folders_are_leads` |
| AC-005 | tests/test_code_health.py › CodeHealthScanTest.test_missing_paths_in_knowledge_are_leads | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_missing_paths_in_knowledge_are_leads` |
| AC-006 | tests/test_code_health.py › CodeHealthScanTest.test_linked_out_and_binary_files_are_not_read | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_linked_out_and_binary_files_are_not_read` |
| AC-007 | tests/test_code_health.py › CodeHealthScanTest.test_folder_without_git_is_walked | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_folder_without_git_is_walked` |
| AC-008 | tests/test_code_health.py › CodeHealthScanTest.test_ignore_entries_and_last_report | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_ignore_entries_and_last_report` |
| AC-009 | tests/test_code_health.py › CodeHealthTextTest.test_command_runs_doctor_waits_for_go_and_never_edits | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_command_runs_doctor_waits_for_go_and_never_edits` |
| AC-010 | tests/test_code_health.py › CodeHealthTextTest.test_agent_requires_evidence_and_confidence | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_agent_requires_evidence_and_confidence` |
| AC-011 | tests/test_code_health.py › CodeHealthTextTest.test_host_copies_exist_and_are_current | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_host_copies_exist_and_are_current` |
| AC-012 | tests/test_code_health.py › CodeHealthTextTest.test_brownfield_setup_offers_a_first_run | `python3 -m unittest discover -s tests -t tests -p test_code_health.py -k test_brownfield_setup_offers_a_first_run` |

## Must never break

- The audit is read-only on the code: the command writes only the report under `.sdlc/.work/code-health/`, and the todo and ignore lines the user picks; no agent writes anything.
- No file outside the repo is read or quoted, whatever links the repo holds (recurring defect: a path rule checked on one form of the path only).
- `/sdlc:doctor` keeps working on its own and keeps its meaning.

## Failure modes

- Scale: a large monorepo → AC-003 (chunks, cap, narrow by path); the duplicate scan caps its leads (AC-004) and skips files over 1 MB.
- Untrusted input: committed links and odd paths → AC-002, AC-006; the ignore file is repo content, read as data only (it can hide findings, never widen what's read) → AC-008.
- Malformed input: an unreadable or binary file → AC-006; a malformed ignore line → AC-008.
- No git, no sdlc setup → AC-007, and the command's text (AC-009).

## Out of scope

- Measuring anything (query counts, CI run times, coverage); the user ruled it out.
- Fixing findings in the command; each fix goes through `/sdlc:start` or the todo file.
- Bugs, security and PII (`/hunt`, `/audit`), style (linters), diff-only review (`/simplify`, `/sdlc:review-pr`).
- A second verifier agent per finding, as `/hunt` has: confidence and evidence instead, to keep the cost down; revisit if findings prove noisy.

## Review

- **Recommended and chosen:** code and security. Code fired because the track is L and Public Surface lists the command. Security fired because repo paths, git's file names and paths named in committed docs reach file-system calls, and committed text reaches agent prompts. Chosen by the trigger list (L, self-chosen).
- **Verdicts:**
  - Code: `.sdlc/.work/findings/2026-11-29-l-health-check/code-reviewer-r1.md` FAIL (CR-1 to CR-5, CR-8, CR-9), then `-r2.md` PASS and `-r3.md` PASS.
  - Security: `security-r1.md` FAIL (SEC-1 to SEC-7, X-1), then `-r2.md` FAIL (R2-1, R2-2), then `-r3.md` PASS.
  - The reviews ran as general-purpose agents on opus with the reviewer brief (see Deviations).
- **Review cap:** after round 2's security FAIL, the user chose one more fix round (`Review cap`: "One more fix round").
- **Fixed** (tests in `tests/test_code_health_review.py` and `tests/test_code_health_plan.py`):
  - **Links on a read or write path (CR-1, SEC-1, SEC-2, r2 R2-1, R2-3).** The last report, the ignore file and the report folder are refused when they are a link or sit under one, wherever the link leads. The scan names this run's report file (`writes.report`), a name nothing holds yet, dangling links included. The command writes only there.
  - **Agents following links (CR-2, SEC-3, SEC-8, r2 R2-2, r3 R3-1).** The auditor has no Bash. It gets `not_read` and `links` as files it never opens; `links` covers every link in the repo, including ignored ones, submodules, nested repos and `node_modules`, capped at 10,000.
  - **Another drive (CR-3, SEC-4):** refused with `not run:`. A scope path that is a link is refused too.
  - **Non-ASCII names (CR-4, X-1):** `git -z`.
  - **One lead per duplicated block, with a line budget (CR-5, CR-6, SEC-6).** The index keys on a hash per window, and the scan skips past 2,000,000 lines.
  - **A build file that is also code (CR-8):** in both lanes.
  - **Bad roots and folders (CR-9, r3 R3-2):** a missing root is refused; an unlistable reports folder means no report; a report folder that is a file is refused.
  - **Stale leads (CR-10):** capped at 100.
  - **Quoted scope paths (CR-11, SEC-11).**
  - **git failures (CR-13):** reported as `git_error`.
  - **FIFOs and growing files (SEC-5):** non-regular files and reads past 1 MB are refused.
  - **git check-ignore (SEC-7, r2 R2-4):** paths through a link are dropped, and the one-at-a-time fallback is capped at 50.
  - **The repo's fsmonitor (SEC-10):** git runs with `core.fsmonitor=false`.
  - **Setup's Report line (CR-7):** names the offer.
- **Tickets** (in `.sdlc/todo.md`):
  - A stale-reference lead can reveal whether a folder outside the repo exists (security r1 SEC-9).
  - A shorter block shared with a third place can miss that place (code r2 R2-3).
  - Two runs on one day can pick the same report name (code r3 R3-3).
  - The `links` list goes whole into every agent's prompt (security r3 R3-2).
  - Memory can reach about 1.3 GB at the line budget (security r2 R2-5).
- **Drift and manual checks:**
  - Deviations: the repo isn't set up for sdlc (this plugin's own repo), so the suite ran on Python 3.9.6 (no 3.10 installed); 1026 tests pass. Two new test files were added (`test_code_health_plan.py`, `test_code_health_review.py`). The script's functions were recorded. `setting-up-projects/SKILL.md` was reworded to stay under 20,000 characters. The reviews ran as general-purpose agents.
  - No `manual` ACs.
  - Smoke-tested on this repo. Among other leads, the scan found 71 identical lines in `hooks/llm.py` and `hooks/review_api.py`, and two `HLT-FR-046` rows in spec 08.
- **Security:** no high open after round 3. No dependency was added, so there was no dependency audit. The security hooks raised nothing.
- **Lessons filed:** a recurring defect in `.sdlc/recurring-defects.md` (a write or read target checked only for links leading out of the repo).
