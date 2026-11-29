# Fix the first code-health report's 28 findings

## Why

**Request (verbatim):** "sovle all for me", after the first `/sdlc:code-health` run on this repo. Asked which set: "All 28 findings (Recommended)".

The report (`.sdlc/.work/code-health/2026-11-29.md`, its lane notes holding each finding's evidence) found three kinds of problem. Some are behaviour that is wrong today:
- the project's security guidance never reaches the security reviewer (CH-1);
- `slice start` refuses a bolded backlog row (CH-4).

Some are hot paths that grow with every finished feature:
- about 200 git processes per commit review (CH-2);
- every hook reads every state file (CH-3);
- the stepper re-reads all state files on every tool call (CH-8);
- the transcript is re-read once per rule (CH-9).

The rest are copies that have drifted or will, dead code, CI and test-suite waste, and docs that no longer match the code. The user wants them all fixed, so that the next code-health run starts from a clean slate.

**The user's words:** "sovle all for me"; scope "All 28 findings", run as one feature in parts, unattended between parts.

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| One feature, nine parts (B1–B9 in `backlog.md`), behaviour fixes first, one Review and one PR at the end | 28 separate changes; one unsplit change | One intent: clear the report. Parts keep each session's context small and each commit reviewable |
| CH-1: llm.py builds its prompts through review_api's functions, so the guidance block, the refute prompt, the diff anchoring and the formatter exist once. review_api keeps its public names | Deleting review_api's builders | Its docstring promises external harnesses the same prompts the hook sends; using them restores the lost guidance block |
| CH-10 and the parity of the copied failing-test parser: a parity test, with the copy kept | Importing ship.py from the seeded CI script | The CI script is seeded standalone into user repos and imports nothing from the plugin (by design) |
| CH-13: one git runner for hooks and scripts alike, `hooks/gitq.py` (`run` → `(code, out, err)`, `text`), always with `core.fsmonitor=false`; the security hooks pass their GIT_CMD as its prefix (`gitutil._git`). Wrappers whose contracts differ on purpose (bytes, raise) stay as thin shims; two subprocess-level shims stay on GIT_CMD (an E2BIG split, a bounded diff) | A runner each for hooks and scripts (the plan at Define) | Scripts already put hooks/ on their path, so one runner serves both; it was changed while building (Deviations) |
| CH-12 vendored brainstorm files (server.cjs, helper.js): delete the unused code and record it in NOTICE.md's patch list | Keeping them line-for-line | NOTICE.md already lists patches to vendored files, so a deletion is recorded the same way |
| Test-suite refactors (CH-22–26) keep every behaviour each removed test checked: a deleted test's unique assertion moves into the test that keeps it | Deleting tests outright | No coverage may be lost |
| CH-27/28: fix every stale line the report lists, and add tests that keep spec requirement IDs unique and the track matrix totals equal to their rows | Text fixes only | Those two drift mechanically, so a test catches the next one |

**Proposals not asked for:** none.

## Acceptance criteria

- **AC-001** (CH-1) Given a repo with `claude-security-guidance.md`, when the hook builds the agentic investigate prompt, then the prompt holds the guidance block exactly as `review_api.build_investigate_prompt` renders it.
- **AC-002** (CH-1) Given the same candidates and diff, the refute prompt and refute system prompt the hook sends are the ones `review_api.build_refute_prompt` and `review_api.AGENTIC_REFUTE_SYSTEM` give, and the diff anchoring is `review_api.tag_diff_anchor`'s.
- **AC-003** (CH-4) Given a backlog whose ID cells are bolded (`**B1**`), when `state.py slice <f> start B1` runs, then it marks that row `in progress`, as `backlog.py next` and `backlog_status` already read it.
- **AC-004** (CH-18) Given state files at different stages, `sdlc_layout.active_at(root, 2, 3)` yields only the active features at those stages, and no hook other than sdlc_layout holds its own `Current: Stage` pattern.
- **AC-005** (CH-5) The state-file template in flow.md and specs 02 and 12 number the stages 1 Define, 2 Build, 3 Review, 4 Ship; spec 12 lists no `Build` field or `build` key.
- **AC-006** (CH-2) Given 50 done features and a commit touching one feature's state file, when the commit-review gate decides, then it runs git at most twice per sha in the commit, whatever the number of done features.
- **AC-007** (CH-3, withdrawn after security review SEC-1) Given a state file whose `Status: active` line sits past its first 4 KB, the guards still see the feature as active: `sdlc_layout.active()` reads every state file whole.
- **AC-008** (CH-21) Given a clean tree, when the git baseline is captured, then `git rev-parse HEAD` runs once.
- **AC-009** (CH-9) Given a transcript and three rules with transcript conditions, when one `evaluate_rules` run evaluates them, then the transcript file is read once.
- **AC-010** (CH-8) Given 30 finished features and one active one, when the stepper band refreshes, then it reads only the newest state file that applies, and with no active feature it reads none after the first refresh with no change.
- **AC-011** (CH-7) ci.yml has a concurrency group per workflow and ref that cancels in-progress runs on pull requests only.
- **AC-012** (CH-11) The suite runs the vendored `scripts/contracts/v1/test_contracts.py` (CI then runs it); its subclass re-run of `TestC4RunHttp` is gone, and the cp1252 test runs once.
- **AC-013** (CH-10) A test fails when `ship.py`'s and the seeded `invariants.py`'s failing-test tables or results differ on a shared corpus of runner outputs.
- **AC-014** (CH-12) The dead symbols the report names are gone from the repo, and the brainstorm `start-server.sh` neither has nor needs a kill-previous-server block.
- **AC-015** (CH-13) Outside the two git runners and the deliberate shims, no hook or script calls `subprocess.run` with a `git` command line, and every git call runs with `core.fsmonitor=false`.
- **AC-016** (CH-14) Repo config is read through one function (`sdlc_scopes.repo_config`, and one committed and one accepted reader). A `.sdlc/config.json` that isn't a JSON object makes `verify.py` refuse with `not run:` instead of a traceback.
- **AC-017** (CH-15) The commit, push and Stop reviews read and record previous findings through shared helpers (`_read_previous_findings`, `_merge_findings`, `_record_findings`), and the commit and push reviews share one review dispatch (`_run_review`); a re-flagged finding that carries a diffHash (Stop's) updates it, as before.
- **AC-018** (CH-19, CH-20) `stop.py` and `userpromptsubmit.py` are shims over one runner, and each smaller copy the report names exists once:
  - role_guard's word scanner;
  - the workbench.json reader;
  - the stale-index sweep;
  - diffstate's reviewed-sha comment;
  - invariants' result printer.
- **AC-019** (CH-16) Given two hook scripts that each take a second, when `hosts/hook.py` runs an event, then it finishes in well under their summed time and merges their outputs in script order.
- **AC-020** (CH-17) Given a workbench with three read-only repos, when one Bash command is checked, then it is lexed at most once per dialect.
- **AC-021** (CH-21) The seeded CI script reads workbench.json once per run.
- **AC-022** (CH-25, CH-26) `tests/helpers.py` provides the shared fixtures (git, config-and-accept, the scaffold runner, the AskUserQuestion round trip), and no other test file defines its own `git()` or `config()` helper.
- **AC-023** (CH-22–24) The duplicated and repeated tests the report names are merged or removed with their unique assertions kept, and the doctor and setup-rendering tests build their set-up repo once per class.
- **AC-024** (CH-27) Every requirement ID in `docs/specs/` is unique, and the stale spec lines the report names are fixed.
- **AC-025** (CH-28) The track matrix's totals rows equal the counts of their own grid, and the docs lines the report names (PRD, runbook, Limitations, Everyday-work, the WSL gotcha) match the code.
- **AC-026** (CH-6) The "Model selection" pointers resolve: `skills/orchestrator/SKILL.md` has a short Model selection section pointing to flow.md's Models rule.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_code_health_fixes_b1.py › ReviewPromptTest.test_investigate_prompt_holds_the_guidance_block | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b1.py -k test_investigate_prompt_holds_the_guidance_block` |
| AC-002 | tests/test_code_health_fixes_b1.py › ReviewPromptTest.test_refute_prompt_and_anchoring_are_review_apis | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b1.py -k test_refute_prompt_and_anchoring_are_review_apis` |
| AC-003 | tests/test_code_health_fixes_b2.py › StateTest.test_slice_start_takes_a_bolded_row | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b2.py -k test_slice_start_takes_a_bolded_row` |
| AC-004 | tests/test_code_health_fixes_b2.py › StateTest.test_active_at_and_one_stage_pattern | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b2.py -k test_active_at_and_one_stage_pattern` |
| AC-005 | tests/test_code_health_fixes_b2.py › DocsTest.test_stages_are_numbered_one_to_four | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b2.py -k test_stages_are_numbered_one_to_four` |
| AC-006 | tests/test_code_health_fixes_b3.py › HotPathTest.test_commit_review_git_calls_dont_grow_with_features | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b3.py -k test_commit_review_git_calls_dont_grow_with_features` |
| AC-007 | manual | the header-only read was withdrawn (security review SEC-1): reading part of a file can't keep the rule that a `Status: active` line anywhere counts; the rule holds at Base too, so no red run. tests/test_code_health_fixes_review.py › test_a_padded_state_file_still_counts_as_active guards it |
| AC-008 | tests/test_code_health_fixes_b3.py › HotPathTest.test_clean_tree_baseline_runs_rev_parse_once | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b3.py -k test_clean_tree_baseline_runs_rev_parse_once` |
| AC-009 | tests/test_code_health_fixes_b3.py › HotPathTest.test_transcript_is_read_once_per_run | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b3.py -k test_transcript_is_read_once_per_run` |
| AC-010 | plugins/sdlc-stepper/tests/stepper.test.tsx › "reads only the newest state file that applies" | `claude plugin test plugins/sdlc-stepper` |
| AC-011 | tests/test_code_health_fixes_b4.py › CiTest.test_ci_cancels_superseded_pr_runs | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b4.py -k test_ci_cancels_superseded_pr_runs` |
| AC-012 | tests/test_code_health_fixes_b4.py › CiTest.test_vendored_contract_tests_run_in_the_suite | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b4.py -k test_vendored_contract_tests_run_in_the_suite` |
| AC-013 | manual | a parity test passes before and after (the two copies are equal today); its worth is catching later drift. Checked in Review by breaking one table and seeing it fail |
| AC-014 | tests/test_code_health_fixes_b5.py › CleanupTest.test_dead_symbols_are_gone | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b5.py -k test_dead_symbols_are_gone` |
| AC-015 | tests/test_code_health_fixes_b6.py › CleanupTest.test_git_runs_through_the_runners | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b6.py -k test_git_runs_through_the_runners` |
| AC-016 | tests/test_code_health_fixes_b6.py › CleanupTest.test_config_is_read_one_way_and_a_non_object_is_refused | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b6.py -k test_config_is_read_one_way_and_a_non_object_is_refused` |
| AC-017 | tests/test_code_health_fixes_b6.py › CleanupTest.test_reviews_record_findings_through_shared_helpers | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b6.py -k test_reviews_record_findings_through_shared_helpers` |
| AC-018 | tests/test_code_health_fixes_b6.py › CleanupTest.test_small_copies_exist_once | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b6.py -k test_small_copies_exist_once` |
| AC-019 | tests/test_code_health_fixes_b7.py › HostTest.test_host_hook_runs_scripts_in_parallel | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b7.py -k test_host_hook_runs_scripts_in_parallel` |
| AC-020 | tests/test_code_health_fixes_b7.py › HostTest.test_workbench_command_is_lexed_once_per_dialect | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b7.py -k test_workbench_command_is_lexed_once_per_dialect` |
| AC-021 | tests/test_code_health_fixes_b6.py › CleanupTest.test_ci_script_reads_workbench_once | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b6.py -k test_ci_script_reads_workbench_once` |
| AC-022 | tests/test_code_health_fixes_b8.py › SuiteTest.test_shared_fixtures_live_in_helpers | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b8.py -k test_shared_fixtures_live_in_helpers` |
| AC-023 | tests/test_code_health_fixes_b8.py › SuiteTest.test_repeated_tests_are_merged | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b8.py -k test_repeated_tests_are_merged` |
| AC-024 | tests/test_code_health_fixes_b9.py › DocsTest.test_requirement_ids_are_unique_and_specs_current | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b9.py -k test_requirement_ids_are_unique_and_specs_current` |
| AC-025 | tests/test_code_health_fixes_b9.py › DocsTest.test_track_matrix_totals_and_docs_match | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b9.py -k test_track_matrix_totals_and_docs_match` |
| AC-026 | tests/test_code_health_fixes_b9.py › DocsTest.test_model_selection_pointer_resolves | `python3 -m unittest discover -s tests -t tests -p test_code_health_fixes_b9.py -k test_model_selection_pointer_resolves` |

## Must never break

- Every hook keeps its decisions: a refactor changes how something is computed, never what a guard allows or denies (the full suite passes after each part).
- The security review still runs, with the same model calls, schemas and fallbacks; only where its prompts are built moves.
- The seeded CI script keeps importing nothing from the plugin.
- No coverage is lost when a test is merged or removed.

## Failure modes

- Concurrency: AC-019's parallel scripts must still merge in a fixed order, and a script that times out must still be reported → AC-019.
- Scale: AC-006, AC-007 and AC-010 are the scale fixes.
- Malformed input: a non-object config → AC-016; a state file shorter than the header read → AC-007.

## Out of scope

- New findings a later code-health run may turn up.
- Changing what any guard decides.

## Review

- **Recommended and chosen:** code and security. The code review fired because the track is L and Public Surface isn't none. The security review fired because the risk is high: the security review's own prompts, the guards' shell lexer and every git call were refactored. Chosen by the trigger list (L, self-chosen); the parts ran unattended at the user's request.
- **Verdicts:**
  - Code: `.sdlc/.work/findings/2026-11-29-l-code-health-fixes/code-reviewer-r1.md` FAIL (CR-1), then `code-reviewer-r2.md` PASS.
  - Security: `security-r1.md` FAIL (SEC-1, SEC-2), then `security-r2.md` PASS.
  - Both reviews ran as general-purpose agents on opus with the reviewer brief; the sdlc agent types weren't loaded in this session.
- **Fixed** (tests in `tests/test_code_health_fixes_review.py`):
  - **SEC-1:** `sdlc_layout.active()` read only each state file's first 4 KB, so padding hid an active feature from the guards (a forged answer got through). It reads each file whole again; the header-only speed-up (CH-3) is withdrawn and AC-007 is now manual.
  - **SEC-2 = CR-1:** the commit-review gate's `_touched` matched git's quoted path names, so a Ship commit in a feature folder with a non-ASCII name went unreviewed. It now reads `diff-tree -z`.
  - **CR-2:** `gitq.run("")` ran git in the hook's own folder; it is now refused.
  - **CR-3:** the stepper could remember a half-written state file; it now remembers only a file that parsed as finished.
  - **CR-4 / SEC-5:** the read-only watch took a git that couldn't run as "no HEAD"; it is now "unreadable", as before.
  - **SEC-6, CR2-2:** the gate reads the stage case-sensitively, exactly as at Base (`stage_of(exact=True)`).
  - **CR-5, CR2-1:** the record and CHANGELOG now say what was built.
- **Tickets** (in `.sdlc/todo.md`):
  - SEC-3: the project's guidance file can close its own tag in the investigate prompt.
  - SEC-4: a script cut by the host hook's deadline makes later scripts' outputs drop.
  - CR-4 rest: `capabilities.committed` reads the disk file when git can't run.
  - CR-6: stricter answers to odd inputs.
  - CH-3: a per-process state cache instead of the withdrawn header read.
  - The vendored contract tests' subclass re-run, upstream.
  - Spec 11's Codex 0.162 against 0.154.0 elsewhere.
  - B8's skipped merges: the spelling loops, `pre`/`pre_hook`, two medium-rated workbench pairs.
- **Drift and manual checks:**
  - Every Deviation is in the state file. The main ones:
    - one runner, `hooks/gitq.py`, instead of the two planned;
    - two shims kept on subprocess;
    - the vendored contracts left unedited;
    - test-file changes, each re-proved red at Base;
    - B8's test merges and the ones skipped on judgment;
    - the SKILL.md size limit kept;
    - the suite run on Python 3.9.6, since 3.10 isn't installed.
  - AC-013 is manual: the code reviewer and I each changed one NAMED pattern in a copy, `test_ci_parity.py` failed both tests, and the restored copy passes.
  - AC-007 is manual: withdrawn (SEC-1). The padded-file test guards the rule.
- **Security:** no high open after round 2. No dependency was added, so there was no dependency audit.
- **Lessons filed:** two recurring defects in `.sdlc/recurring-defects.md`: a speed-up that reads part of what a guard decides from, and a git path list read without `-z`.

