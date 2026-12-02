# Review converges: a real closing check, Cut scope at the cap, best-effort guards, rounds 2 to 3

## Why

**Request (verbatim):** "yes, start it all 5", for [issue #179](https://github.com/tammai/sdlc/issues/179): rounds 2+ always run `sdlc:code-reviewer` with the brief's Round 2 section; `Cut scope` at the `Review cap` question; the threat model for text guards in § Severity; Define checks guard design; keep `review_rounds` at 2–3. Asked for the new top of the range, the user chose 3 ("3 (Recommended)"; values 4–9 already in config clamp to 3, not 2).

The long review runs (4–7 rounds) were M or S, every round run by the built-in `code-review`, on guards against the agent itself. Round 2 was meant to be a closing check told round 1's findings, but the built-in skill can't be told them, so each round was a fresh full review. Guard bypasses were rated high by default, the cap question offered no scope cut (the lesson in `knowledge/gotchas/text-guards-dont-converge.md`), and the cap went up to 9. Checked against the repo before starting: `flow.md:155,162`, `review-brief.md:37,41`, `s-track.md:22` (S has the same gap: `2026-11-26-s-drift-from-fork-point` ran 5 rounds).

## Decisions

| Decision | Chosen | Ruled out | Why |
|---|---|---|---|
| Who runs round 2+ of the code review | `sdlc:code-reviewer` on `opus`, its prompt naming round 1's report and review-brief.md's Round 2 section, on M and S | Keeping the built-in skill with a note | The built-in command takes no note (text after the flags is the target), so it can't be a closing check |
| Enforcing it | `review_report.py` refuses `--agent code-reviewer` once a code-reviewer report exists, naming `sdlc:code-reviewer` | Instruction only | The built-in skill's findings reach a report only through this script, so the refusal is a structural stop, not a text guard |
| Cut scope at the cap | A fourth option, `Cut scope`, recommended when the last round's highs come from the previous round's fixes or are another variant of a class already open; it names what would go; the cut is recorded in `## Decisions` and as a `scope cut round <N>` deviation; the answer grants one round like any answer (the reduced change gets its check) | A new hook state for cuts; detecting the condition in code | The hook already grants one round per answer; whether highs came from fixes is a reading of the reports, which the orchestrator does |
| Guard severity | review-brief.md § Severity: a bypass of a guard on command text or agent-writable state that needs a crafted command is medium (or a ticket), unless the spec names that guard a security boundary; Define writes such a guard's must-never-break line as best effort | Letting the orchestrator lower highs | It may still never lower one; the severity is set by what Define wrote |
| Guard design in Define | A change adding a guard on command text or agent-writable state names its state or structural check in `## Decisions` before Build | A review-time rule | Records show the conclusion reached at round 3–4; Define is where it's cheap |
| Range of `review_rounds` | 2 to 3 (user's choice); a config value 4 to 9 (valid before) counts as 3; anything else still counts as 2; the typed command and `scaffold.py review-rounds` refuse 4+ | Resetting 4–9 to 2; keeping 9 and documenting | A repo that set 5 meant "more than 2"; clamping honours that within the new top |
| ADRs | Amend 0023 (round 2's reviewer) and 0029 (range) in place, dated | A new ADR | The decisions stand; their runner and bound move |

## Acceptance criteria

- **AC-001** Given a code-reviewer report already exists for a feature, when `review_report.py --agent code-reviewer` is run for a later round, then it refuses (exit 1), naming `sdlc:code-reviewer`, and writes nothing; a `dependency-audit` report for a later round is still written.
- **AC-002** `flow.md`, `s-track.md` and `review-brief.md` say that from round 2 the code review is always `sdlc:code-reviewer`, given round 1's report; flow.md's closing check no longer reruns the built-in `code-review`.
- **AC-003** Given a feature held at the review cap, the hook's deny message offers cutting scope; `flow.md` and `s-track.md` list `Cut scope` among the `Review cap` options with when it is recommended.
- **AC-004** The reviewer brief's Severity section states that a bypass of a best-effort guard by a crafted command is not high unless the spec names the guard a security boundary.
- **AC-005** `flow.md` Define and `s-track.md` require a change that adds a guard on command text or agent-writable state to choose a state or structural check before Build.
- **AC-006** `scaffold.py review-rounds 3` records 3; `4` is refused with a message naming "2 to 3".
- **AC-007** Given config committed with `review_rounds: 5` before the feature, a failing round 2 doesn't hold the work and a failing round 3 does; a typed `/sdlc:setup review-rounds 5` is named out of range ("2 to 3") and grants nothing; values 1, 10 and "4" still count as 2.
- **AC-008** Given config `review_rounds: 5`, the settings menu's row shows 3 and names 5 as the value it doesn't honour.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_review_convergence.py › ReviewConvergenceTest.test_a_later_code_review_report_is_refused | `python3 -m unittest discover -s tests -t tests -p test_review_convergence.py -k test_a_later_code_review_report_is_refused` |
| AC-002 | tests/test_review_convergence.py › ReviewConvergenceTest.test_round_two_is_sdlc_code_reviewer_in_the_flow | `python3 -m unittest discover -s tests -t tests -p test_review_convergence.py -k test_round_two_is_sdlc_code_reviewer_in_the_flow` |
| AC-003 | tests/test_review_convergence.py › ReviewConvergenceTest.test_the_cap_offers_cut_scope | `python3 -m unittest discover -s tests -t tests -p test_review_convergence.py -k test_the_cap_offers_cut_scope` |
| AC-004 | tests/test_review_convergence.py › ReviewConvergenceTest.test_severity_states_the_guard_threat_model | `python3 -m unittest discover -s tests -t tests -p test_review_convergence.py -k test_severity_states_the_guard_threat_model` |
| AC-005 | tests/test_review_convergence.py › ReviewConvergenceTest.test_define_checks_guard_design | `python3 -m unittest discover -s tests -t tests -p test_review_convergence.py -k test_define_checks_guard_design` |
| AC-006 | tests/test_review_convergence.py › ReviewConvergenceTest.test_scaffold_takes_two_to_three | `python3 -m unittest discover -s tests -t tests -p test_review_convergence.py -k test_scaffold_takes_two_to_three` |
| AC-007 | tests/test_review_convergence.py › ReviewConvergenceTest.test_a_value_above_three_counts_as_three | `python3 -m unittest discover -s tests -t tests -p test_review_convergence.py -k test_a_value_above_three_counts_as_three` |
| AC-008 | tests/test_review_convergence.py › ReviewConvergenceTest.test_the_settings_row_shows_the_clamped_value | `python3 -m unittest discover -s tests -t tests -p test_review_convergence.py -k test_the_settings_row_shows_the_clamped_value` |

## Must never break

- The agent's own edit to config can still only lower a feature's cap; a raise needs the user's typed command or a value committed before Base.
- Each answer to `Review cap` (any option, `Cut scope` included) or user prompt grants exactly one more round, as before.
- Round 1 of an M or S code review still runs the built-in `code-review` where the agent has it; the built-in's round-1 report is still written by `review_report.py`.
- A dependency audit's report in any round is still written by `review_report.py`.
- The orchestrator still never lowers a severity or waives a finding itself.

## Out of scope

- Detecting in code that a round's highs came from the previous round's fixes: the orchestrator reads the reports.
- A test that a reviewer actually rates a crafted bypass medium: that is model judgment; AC-004 checks the rule is stated.
- Re-rating past features' findings.

## Review

- **Fired:** code review, because `## Public Surface` changes the `review_rounds` config range. Risk is low, so it ran without asking.
- **Round 1, FAIL** (the built-in `code-review high --max-findings all`, findings rated by the orchestrator):
  - C1 (high): the settings menu offered review_rounds 5. Fixed: it offers 2 or 3.
  - C2 (high): Cut scope didn't move the cut criteria out of the record. Fixed in round 2's fix.
  - C3 (medium bug): a clamped 4–9 was shown as ignored. Fixed: the docs say it counts as 3.
  - C4 (medium bug): the docs advised typing a higher number at the top of the range. Fixed: only while the cap is below 3.
  - C5 (low): the hook ran as bare `python3` in the new test. Fixed.
  - Tests: `tests/test_review_convergence_r1.py`.
- **Round 2, FAIL** (`sdlc:code-reviewer`, told round 1's report: the new rule applied to itself). R2-C1 (high): C2's fix still left the cut criterion's id in the change file, and verify.py reads every id. This was C2 not fully fixed, not a bug a fix added. At `Review cap`, the user chose one more fix round. Fixed in the docs only: the cut is named by behaviour and its id leaves the change file. `tests/test_review_convergence_r2.py` runs verify.py on such a record.
- **Round 3, PASS** (`sdlc:code-reviewer`). R3-1 (medium bug): a cut task needed a `task <n> What/Why/Effect` deviation for the drift check. Fixed test first, and `$V` closed it without another round. R3-2 and R3-3 (low) were fixed in passing: no cut id in `## Review`, and re-red the surviving ACs in an edited locked test.
- **Tickets:** none.
- **Drift:** recorded in Deviations: extra docs from the stale-docs audit, the `from_config` helper, the host copy of setup.md, and two test changes (each re-red at Base).
- **Lessons filed:** a recurring defect in `.sdlc/recurring-defects.md` ("a flow step edits the record without checking what verify.py reads from it").
