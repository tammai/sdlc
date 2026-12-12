# A review fix that changes behaviour stays inside the request

## Why

The 2026-12-11 cost and quality audit (BENCH-01): on the HMAC task the three worst attempts came from review fixes that added a rejection rule (lone surrogates, an all-zero key), one of which rejects a valid signature; the two best came from a round-1 finding that was a test gap. `flow-review.md` § 3 fixes every medium and low "bug in code this change touched" without asking, reviewers called input the request never mentions a bug, one stretched an AC to "for all inputs" to make a high, and the same finding was rated low, medium and high in different runs. Those fixes also cause round 2, the largest cost on high-risk work. The user's request: "dùng advisor rồi quyết định, bỏ qua bước benchmark vì nó tốn kém, chỉ cần thực hiện các bước để tối ưu, ưu tiên hàng đầu vẫn là code quality"; the advisor put this second, after the test rules.

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| The rule, in every place a finding is rated: a fix that makes the code reject, or return a different result for, an input the request's own words accept is a decision, not a bug: a ticket with the reviewer's case. It stays a bug when a caller following the request gets a wrong result, a crash, an unhandled error or an unsafe accept (a forged signature passing, a path escaping). A finding that reaches an AC only by reading it as "for all inputs" is a question for the spec, never a high. A fix that only adds or tightens a test is always made now | asking the user about each such finding | no extra stop; the ticket is named in `## Review`, so the user can still make it a change |
| Rating places: `review-brief.md` Severity, `agents/code-reviewer.md` Severity, `flow-review.md` § 3 (the orchestrator rates the built-in `code-review`'s findings, which never reads the brief) and `s-track.md` step 5; recorded in spec 03 (SCO-FR-023) and ADR 0023 | the brief alone | the built-in skill's findings are rated by the orchestrator, so the rule must sit there too |
| A test asserts the same phrases in all four places | no test | the four copies can't drift apart unseen |

## Acceptance criteria

- **AC-001** Each of the four rating places states the rule: a behaviour change past the request is a decision (ticket), a wrong result, crash or unsafe accept for a caller following the request stays a bug, an AC read "for all inputs" is never high, and a test-only fix is always made.
- **AC-002** Spec 03 and ADR 0023 record the rule.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_review_fix_scope.py › test_every_rating_place_makes_a_behaviour_change_past_the_request_a_ticket | `python3 -m unittest discover -s tests -t tests -p test_review_fix_scope.py -k test_every_rating_place_makes_a_behaviour_change_past_the_request_a_ticket` |
| AC-002 | tests/test_review_fix_scope.py › test_spec_and_adr_record_the_rule | `python3 -m unittest discover -s tests -t tests -p test_review_fix_scope.py -k test_spec_and_adr_record_the_rule` |

## Must never break

- A security issue, data loss, a failing AC or a must-never-break line is still high and still fixed.
- The existing review texts the tests pin (`tests/test_review_convergence.py` and others) still hold.

## Out of scope

- Which fixes run without another round from round 2 on (a separate change).
- Measuring the effect (no benchmark, at the user's word).

## Review

No review ran: low risk, no trigger fired; every AC red then green (verify.py). Full suite on Python 3.10: 1147 tests OK (4 skipped); hosts.py check: no stale host files.
