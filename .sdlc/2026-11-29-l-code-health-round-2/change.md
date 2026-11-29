# Code health round 2: the second report's findings, every open todo, and issue #157

## Why

**Request (verbatim):** "fix all, fix all todos, check issues list and solve them too, plan them all then working on them". This came after the second `/sdlc:code-health` run (`.sdlc/.work/code-health/2026-11-29-2.md`, its lane notes holding each finding's evidence).

The scope has three sources:
- **The report's 17 findings:**
  - CH-1, a guard that disagrees with the commit-review gate;
  - CH-2, a doctor crash;
  - the rest: cleanups, speed-ups, test fixtures and docs.
- **Every open item in `.sdlc/todo.md`:** baseline and CI gaps, plan-approval leftovers, guarded changes, and the two code-health leftover lists.
- **The one open GitHub issue:** #157. The model router denies a `web-fetch` dispatch that names no model.

The user wants them planned first, then worked through.

**The user's words:** as above. At approval: approval records "Document the limit"; the vendored subclass "Note it, no issue"; the plan "Approve".

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| One feature, parts B1-B7 (`backlog.md`); guard and security fixes first (B1-B3), then cleanups, speed-ups, tests, docs and the close-out | One PR per item | One intent: clear the report, the todo file and the issue list; parts keep each commit reviewable |
| **CH-1:** one `sdlc_layout.is_active(text)` rule: `^Status:\s*active\b`, any case, anywhere in the file, as the guards read it. The commit-review gate uses it too, so `Status: active - paused` is reviewed. One `base_of(text)` for the `Base:` line | Keeping the gate's stricter rule | The gate's rule let a commit skip its review; every guard already used the layout rule |
| **#157:** `web-fetch` is exempt from "name the subagent's model", as `fork` is | Asking for a model there | It stands in for a tool, not delegated work; the exemption skips only the model check |
| **CI growth check on a git failure** (`check_baseline`): fail closed with `baseline_unchecked` when `git show <base>:<path>` fails for any reason other than the file being absent at a base that exists (`git cat-file -e <base>` succeeds) | Passing as "no baseline yet" | A shallow clone or a git error skipped the check |
| **Baseline:** one `configured_baseline` and `baseline_rows` in `sdlc_scopes`, used by Ship, scaffold, doctor, the trust anchor and the seeded CI script's mirror (parity-tested). The trust anchor watches the configured file. CI's growth check and its waiver read the file at `Base:`, as Ship does. A waiver refuses a run where a non-test step failed beside listed tests. A loosely matched name (a leaf matching two listed tests) is refused | Separate readers | They already disagreed, and doctor crashed |
| Fail-fast runs whose skipped tests nobody can see stay a documented limit (Limitations) | Guessing skipped tests | The run's output doesn't name them |
| **Plan-approval leftovers:** the floor applies only while the current policy still covers its track (a relaxed policy lowers what waits). `scaffold.py approval` in advisory says the policy isn't enforced. The `.sdlc/.work/` folder the hooks create holds a `.gitignore` of `*`, so `asked.json` is never untracked noise in an app repo | — | Each is the smallest fix for its leftover |
| **Nested-repo approval:** a feature whose state file sits in a nested repo is recorded and listed under `<nested-repo-path>/<name>`; the session repo's own features keep their bare names, so 3.16 records, typed `approve <name>` and dialog matching keep working; the hook lists nested repos' waiting features | Per-repo keys for every feature (tried; broke typed approval and old records) | Namespacing only the nested case leaves every existing path as it was |
| **Approval records the agent can write:** documented as a limit (Limitations, spec 02), the todo closed with the reason (the user's call at approval) | A text guard (tried for four rounds); moving the stores to plugin data (raises the bar, guarantees nothing) | A store a same-user agent can't reach doesn't exist without another process |
| **Guarded changes and ignored files:** check git-ignored files whose names are on the guards' own manifest and lint-config list (a bounded set: `git ls-files -o -i --exclude-standard -- <those names>`), plus changes to `.gitignore`/`.git/info/exclude` that newly hide one | Listing every ignored file | The guards' names are a closed list, so the check is bounded |
| **SEC-3:** the project's guidance block escapes a closing `</project-security-guidance>` inside the file. **SEC-4:** the host hook keeps the outputs of scripts that finished when one is cut by the deadline (the call still reports incomplete). **CR-4:** `capabilities.committed` refuses when git can't run (Ship stops) instead of reading the disk file. **CR-6:** `ui_globs` reads a `null` config as `{}` again | — | Each restores the safer or earlier answer |
| **Code-health leftovers:** the stale-reference check never stats a folder outside the repo; report names carry a time (`<date>-<HHMMSS>.md`), so two runs never pick one name; agents get links grouped by folder when there are more than 200; the duplicate index counts window hashes first and keeps positions only for repeated ones, cutting memory several-fold | — | Each closes its leftover |
| **Withdrawn, with reasons recorded:** the CH-3 per-process cache (each hook is its own process: nothing to share); merging the `.git`/`.claude`/`.sdlc` spelling loops and `pre`/`pre_hook` (not duplicates: each holds cases the other lacks, and they set a different project folder). The two workbench pairs are merged (the second run rates one high) | — | Judged once; the todo lines close with the reason |
| **The vendored contract tests' subclass:** kept as an upstream note in the todo file, nothing posted (the user's call at approval) | Editing the vendored copy; opening an upstream issue | It is byte-identical upstream (MANIFEST-checked) |
| Spec 11's Codex 0.162 and the 0.154.0 elsewhere record different checks (hooks vs setup and join): Limitations names both | Picking one | Both are true |

**Proposals not asked for:** none.

## Acceptance criteria

B1, the guards:
- **AC-001** (CH-1) A state file saying `Status: active - paused` is active for `sdlc_layout.active()` and for the commit-review gate alike, and the gate reviews its commit. No hook other than sdlc_layout holds its own `Status: active` or `Base:` pattern.
- **AC-002** (#157) A `web-fetch` dispatch with no model is not denied while a feature is active; a `general-purpose` one still is.
- **AC-003** (todo) CI's growth check fails with `baseline_unchecked` when the base commit is missing or git errors, and passes when the base exists without the baseline file.

B2, the baseline:
- **AC-004** (CH-2) doctor reports a non-string or blank `baseline` as a warning, never a traceback, and Ship, scaffold, doctor, the trust anchor and CI read the same baseline path and rows (parity-tested).
- **AC-005** (todo) The trust anchor raises a notice when a failing test is added to a baseline file configured outside `.sdlc/baseline.md`.
- **AC-006** (todo) CI's growth check and waiver read the baseline as it was at `Base:`; a waiver refuses a run where a non-test step failed, and refuses a name that matches two listed tests by its leaf.

B3, approval and guarded changes:
- **AC-007** (todo) After the policy is relaxed so it no longer covers a feature's floor track, `advance 2` no longer waits for approval; `scaffold.py approval` in advisory mode says nothing is enforced; the `.sdlc/.work/` folder a hook creates is ignored by git on its own.
- **AC-008** (todo) A feature in a nested repo is approved by `approve <nested-path>/<name>` and listed from the outer session, while a session-repo feature's bare name still works.
- **AC-009** (todo) A guarded lint config or manifest that git ignores, or a `.gitignore` change that hides one, is a guarded change.
- **AC-010** (SEC-3, SEC-4, CR-4, CR-6) A guidance file's closing tag is escaped; the host hook keeps finished scripts' outputs when one is cut; `capabilities.committed` refuses when git can't run; `ui_globs` reads a `null` config as `{}`.

B4, cleanups:
- **AC-011** (CH-3, CH-4) The unused imports and dead functions the report names are gone (review_api's `filter_by_severity` is kept for upstream parity and named in NOTICE.md).
- **AC-012** (CH-5, CH-9) The stepper never reads a reserved `.sdlc` folder as a feature, and its desktop and terminal status words come from one function (no `B2  ` for an untitled part).
- **AC-013** (CH-6, CH-10, CH-11) Each small copy the report names exists once: AC entries, the plugin-version encoder, the provider list, the rule `paths:` reader, the config-dir resolver, Ship's changed-file lister, the record reader.

B5, speed:
- **AC-014** (CH-7, CH-12) Per call or per run, the work the report names runs once:
  - freshness reads the config once per check;
  - the gate runs one `diff-tree` per commit;
  - the watch reads HEAD once;
  - verify resolves branched repos once;
  - diff_stats runs one grep for all new names;
  - prune lists features once.
- **AC-015** (code-health leftovers) The stale-reference check never stats outside the repo; report names carry a time; links over 200 reach agents grouped by folder; the duplicate index keeps positions only for repeated windows.

B6, tests:
- **AC-016** (CH-8) CI checks host copies once, and the parallel-hooks test proves overlap without a wall-clock bound.
- **AC-017** (CH-13) Test files use `helpers.scaffold`, `helpers.decision`, `ProjectTestCase.read`/`read_json`/`outside_dir`, `helpers.own_tests` and `ask_user_question(record=)`; none keeps its own copy.
- **AC-018** (CH-14, CH-15, todo) Set-up repos and the workbench template are built once per module; the review-round test files subclass their first-round fixtures; the two workbench pairs and the stepper's stubs are merged, with no assertion lost.

B7, docs:
- **AC-019** (CH-16, CH-17) The doc lines the report names match the code. Spec 12 covers every `state.py` subcommand and event.

B7, close-out:
- **AC-020** Every open item in `.sdlc/todo.md` from before this feature is done or closed with its reason, and issue #157 is closed by the PR.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_round2_b1.py › GuardTest.test_one_active_rule_for_guards_and_gate | `python3 -m unittest discover -s tests -t tests -p test_round2_b1.py -k test_one_active_rule_for_guards_and_gate` |
| AC-002 | tests/test_round2_b1.py › GuardTest.test_web_fetch_needs_no_model | `python3 -m unittest discover -s tests -t tests -p test_round2_b1.py -k test_web_fetch_needs_no_model` |
| AC-003 | tests/test_round2_b1.py › GuardTest.test_ci_growth_check_fails_closed | `python3 -m unittest discover -s tests -t tests -p test_round2_b1.py -k test_ci_growth_check_fails_closed` |
| AC-004 | tests/test_round2_b2.py › BaselineTest.test_one_baseline_reader_and_no_doctor_crash | `python3 -m unittest discover -s tests -t tests -p test_round2_b2.py -k test_one_baseline_reader_and_no_doctor_crash` |
| AC-005 | tests/test_round2_b2.py › BaselineTest.test_anchor_watches_the_configured_baseline | `python3 -m unittest discover -s tests -t tests -p test_round2_b2.py -k test_anchor_watches_the_configured_baseline` |
| AC-006 | tests/test_round2_b2.py › BaselineTest.test_ci_reads_the_baseline_at_base_and_waives_strictly | `python3 -m unittest discover -s tests -t tests -p test_round2_b2.py -k test_ci_reads_the_baseline_at_base_and_waives_strictly` |
| AC-007 | tests/test_round2_b3.py › ApprovalTest.test_relaxed_policy_advisory_report_and_ignored_work_folder | `python3 -m unittest discover -s tests -t tests -p test_round2_b3.py -k test_relaxed_policy_advisory_report_and_ignored_work_folder` |
| AC-008 | tests/test_round2_b3.py › ApprovalTest.test_nested_repo_features_are_namespaced | `python3 -m unittest discover -s tests -t tests -p test_round2_b3.py -k test_nested_repo_features_are_namespaced` |
| AC-009 | tests/test_round2_b3.py › ApprovalTest.test_ignored_guarded_files_are_seen | `python3 -m unittest discover -s tests -t tests -p test_round2_b3.py -k test_ignored_guarded_files_are_seen` |
| AC-010 | tests/test_round2_b3.py › ApprovalTest.test_security_leftovers | `python3 -m unittest discover -s tests -t tests -p test_round2_b3.py -k test_security_leftovers` |
| AC-011 | tests/test_round2_b4.py › CleanupTest.test_dead_code_and_imports_gone | `python3 -m unittest discover -s tests -t tests -p test_round2_b4.py -k test_dead_code_and_imports_gone` |
| AC-012 | plugins/sdlc-stepper/tests/stepper.test.tsx › "reserved .sdlc folders are never read as features, and both surfaces say the same words" | `claude plugin test plugins/sdlc-stepper` |
| AC-013 | tests/test_round2_b4.py › CleanupTest.test_small_copies_exist_once | `python3 -m unittest discover -s tests -t tests -p test_round2_b4.py -k test_small_copies_exist_once` |
| AC-014 | tests/test_round2_b5.py › SpeedTest.test_repeated_work_runs_once | `python3 -m unittest discover -s tests -t tests -p test_round2_b5.py -k test_repeated_work_runs_once` |
| AC-015 | tests/test_round2_b5.py › SpeedTest.test_code_health_leftovers | `python3 -m unittest discover -s tests -t tests -p test_round2_b5.py -k test_code_health_leftovers` |
| AC-016 | tests/test_round2_b6.py › SuiteTest.test_ci_and_parallel_test | `python3 -m unittest discover -s tests -t tests -p test_round2_b6.py -k test_ci_and_parallel_test` |
| AC-017 | tests/test_round2_b6.py › SuiteTest.test_fixtures_come_from_helpers | `python3 -m unittest discover -s tests -t tests -p test_round2_b6.py -k test_fixtures_come_from_helpers` |
| AC-018 | tests/test_round2_b6.py › SuiteTest.test_built_once_and_merged | `python3 -m unittest discover -s tests -t tests -p test_round2_b6.py -k test_built_once_and_merged` |
| AC-019 | tests/test_round2_b7.py › DocsTest.test_docs_match_the_code | `python3 -m unittest discover -s tests -t tests -p test_round2_b7.py -k test_docs_match_the_code` |
| AC-020 | tests/test_round2_b7.py › DocsTest.test_todo_closed | `python3 -m unittest discover -s tests -t tests -p test_round2_b7.py -k test_todo_closed` |

## Must never break

- A refactor changes how a guard computes, never what it allows, denies or reviews, except where an AC says so; and every such change makes a guard stricter, never looser.
- The seeded CI script keeps importing nothing from the plugin; its copies of shared rules stay parity-tested.
- No test assertion is lost when tests merge.

## Failure modes

- Untrusted input: committed state and config files steering a gate → AC-001, AC-003, AC-004 to AC-006, AC-009.
- Persisted data: 3.16-era approval records and typed `approve <name>` keep working → AC-008.
- Scale: AC-014, AC-015.

## Out of scope

- New findings a third run may turn up.
- A store for approval records that no same-user process can write (it doesn't exist without a second process; see Decisions).

## Review

- **Recommended and chosen:** code and security. Both fired from the trigger list: the track is L and the risk is high (the commit-review gate, plan approval, guarded changes, the baseline checks and the security hook's guidance block all changed). The user chose a third round at the review cap.
- **Verdicts** (general-purpose agents on opus with the reviewer brief; their reports came back in-session, not as files):
  - Round 1, security: PASS with four lows (a `..n` folder keyed as outside; the nested-repo listing following folder links; the guidance tag escaped spelling by spelling; a folder hidden whole by an ignore rule). Code: FAIL (H1 the hidden folder, M1 an ignored file from before Base reported on every feature, M2 a shallow CI checkout failing every waivable run, M3 the tag, M4 other hooks making `.sdlc/.work` without its `.gitignore`; six lows).
  - Round 2 (closing, code and security): FAIL. N1: a project below the git top level never saw a new ignore rule. N2: the freshness hook, verify and Ship made `.sdlc/.work` directly. Also N3 to N9.
  - Round 3 (the user's extra round): FAIL. H1: a rule with a leading space slipped past the text match. H2: a folder hidden by `.git/info/exclude` was never seen, and Limitations said otherwise. Also M1 (a same-size rewrite kept the id), M2 (two more `.work` creators) and L1 to L3.
- **Fixed:** everything above, in dcd560f, cc89181 and 55ad45f, with tests in `tests/test_round2_b1.py` to `b5.py`. Round 3 changed the approach rather than adding spellings. A wholly ignored folder now counts by what it holds: a watched file written since Base (whatever rule hides it), or a `.gitignore` line new since Base, found by git's own line number. Its content is in the item's id. Dependency and build folders count only through a new line. A test fails on any `.sdlc/.work` creator that bypasses `sdlc_scopes.ensure_work_dir`.
- **Not reviewed again:** the round-3 fixes (55ad45f). The suite (1069 tests), the stepper tests and verify pass on them.
- **Left, with reasons** (in Limitations, or as a ticket):
  - `sdlc_layout.active()` keeps a plain `open`. Refusing a linked state file would make every guard skip that feature, which is looser.
  - A file's time is the agent's to set, as the ignored file itself is.
  - A watched file put into a dependency folder that was already ignored isn't seen.
  - Round-3 L3 is a ticket: an old untracked file newly hidden by reordering or deleting a negation in `.gitignore`, without any new line.
- **Learn:** three entries in `.sdlc/recurring-defects.md`: a delimiter escaped spelling by spelling; "outside" tested with `startswith("..")`; a git listing that collapses what the guard needs. Round 3 showed again that matching rule text doesn't converge (`knowledge/gotchas/text-guards-dont-converge.md`).
