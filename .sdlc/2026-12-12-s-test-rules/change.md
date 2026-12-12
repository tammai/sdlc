# Test rules for projects: known answers, boundaries, the wrong implementation each test kills

## Why

The 2026-12-11 cost and quality audit (BENCH-02): the best attempts used known-answer vectors, tested each input class at its edges and named what their tests caught; the weakest compared the code with itself (`createHmac` computing the expected value) and one hardening fix rejected a valid input with no test of its valid neighbour. The project's test rule says none of this. The user's request: "dùng advisor rồi quyết định, bỏ qua bước benchmark vì nó tốn kém, chỉ cần thực hiện các bước để tối ưu, ưu tiên hàng đầu vẫn là code quality"; the advisor ranked these rules first (lowest risk, acts where code is written).

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| Five rules in `templates/project/rules/tests.md`, worded as minimums ("the others may be derived") | "one table per input class" | the table is style; a minimum avoids padded suites |
| A spy is allowed only for a property the request demands that no output shows (e.g. a constant-time compare), as an exception on the mock line | a general relaxation | keeps "mock only at boundaries" the default |
| "No round or finding ids" in tests; "unreachable try/catch" as an example on code-style's existing "cases that can't happen" line | a new code-style rule | the line already exists; an example sharpens it |
| No migration: the rule files are generated and regenerated on `/sdlc:upgrade` | a migration | the header says so |

## Acceptance criteria

- **AC-001** The projects' test rule asks for at least one known-answer value per behaviour (others may be derived), each input class first and last, the wrong implementation each test kills, the nearest valid input beside a new rejection, a spy only for a property no output shows, and no round or finding ids.
- **AC-002** The code-style rule names unreachable error handling as a case that can't happen.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_rule_templates.py › test_tests_rule_asks_for_known_answers_boundaries_and_the_wrong_implementation_killed | `python3 -m unittest discover -s tests -t tests -p test_rule_templates.py -k test_tests_rule_asks_for_known_answers_boundaries_and_the_wrong_implementation_killed` |
| AC-002 | tests/test_rule_templates.py › test_code_style_names_unreachable_error_handling | `python3 -m unittest discover -s tests -t tests -p test_rule_templates.py -k test_code_style_names_unreachable_error_handling` |

## Must never break

- The rule templates still render (`scaffold.py render`) and keep their `paths:` front matter.
- Existing rules stay: test first, observable behaviour, no skips, no weakened assertions, full suite.

## Out of scope

- Measuring the effect (no benchmark, at the user's word).
- The review-side rules (BENCH-01), a separate change.

## Review

No review ran: no trigger fired. Full suite on Python 3.10: 1147 tests OK (4 skipped).
