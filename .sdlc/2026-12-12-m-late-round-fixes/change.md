# Fixes after the last review are local or ticketed

## Why

From round 2, only a high fails a review, and a medium or low bug it lists is fixed test first and closed by `verify.py` with no reviewer looking at the fix. In BENCH-07 (2026-12-11) that path let new code in unreviewed: round 3's fix for an unconfirmed medium (R3-M1, confidence 65) sliced `communicate()` and dropped stdin, a high caught only because another high forced round 4; three of the seven highs after round 1 came from earlier fixes or cuts, and round 1's "structural fix" (a new process module) was new code that needed three more rounds. The 2026-12-11 audit didn't name this; the independent advisor did, and ranked it third. The user's request: "dùng advisor rồi quyết định, bỏ qua bước benchmark vì nó tốn kém, chỉ cần thực hiện các bước để tối ưu, ưu tiên hàng đầu vẫn là code quality".

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| From round 2, a medium or low bug is fixed without another round only when the fix adds or tightens a test, or is a local correction inside the lines the change already touches; one that adds mechanism (a new function, module, code path, process, signal or platform handling) is a ticket. An `unconfirmed` finding is never fixed after the last review: a ticket with its probe | fixing every listed bug | `verify.py` can stand in for a reviewer only for a fix that small |
| From round 2, a high whose fix adds mechanism goes to the user (the round cap's options) before it is built, recommending `Cut scope` or a ticket | another fix round by default | BENCH-07's late highs came from such fixes |
| Round 1: a structural fix larger than the change it fixes is a design decision in `## Decisions` before it is built | fixing it in passing | the new code is the largest diff of the round and needs its own review |
| In `flow-review.md` § 3, the brief's Round 2 section, `s-track.md` step 5, spec 03 SCO-FR-030 and ADR 0023 §7; a test asserts the phrases | the flow alone | the reviewer has to list late findings the same way |

## Acceptance criteria

- **AC-001** The flow, the brief and the S track say that from round 2 a medium or low bug is fixed without another round only inside the lines the change already touches or as a test; one that adds mechanism, or an unconfirmed one, is a ticket.
- **AC-002** The flow and the S track send a late high whose fix adds mechanism to the user before it is built.
- **AC-003** The flow makes a structural fix larger than the change a decision first.
- **AC-004** Spec 03 and ADR 0023 record it.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_late_round_fixes.py › test_from_round_two_only_a_local_fix_runs_without_a_review | `python3 -m unittest discover -s tests -t tests -p test_late_round_fixes.py -k test_from_round_two_only_a_local_fix_runs_without_a_review` |
| AC-002 | tests/test_late_round_fixes.py › test_a_late_high_that_needs_new_mechanism_goes_to_the_user | `python3 -m unittest discover -s tests -t tests -p test_late_round_fixes.py -k test_a_late_high_that_needs_new_mechanism_goes_to_the_user` |
| AC-003 | tests/test_late_round_fixes.py › test_a_structural_fix_is_decided_first | `python3 -m unittest discover -s tests -t tests -p test_late_round_fixes.py -k test_a_structural_fix_is_decided_first` |
| AC-004 | tests/test_late_round_fixes.py › test_spec_and_adr_record_it | `python3 -m unittest discover -s tests -t tests -p test_late_round_fixes.py -k test_spec_and_adr_record_it` |

## Must never break

- Round 1 still fails on every high and bug, and its fixes are still made test first.
- The round cap and its `Review cap` question are unchanged; `review_report.py`'s verdicts are unchanged.

## Out of scope

- Define asking for a decision when a plan spawns processes or names platforms (a later change).
- Measuring the effect (no benchmark, at the user's word).

## Review

No review ran: low risk, no trigger fired; every AC red then green (verify.py). Full suite on Python 3.10: 1151 tests OK (4 skipped).
