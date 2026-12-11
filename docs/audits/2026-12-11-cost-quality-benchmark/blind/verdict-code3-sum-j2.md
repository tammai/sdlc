# Verdict: code3-sum (judge j2)

Request: `sum(values: number[])` that adds every value and throws a RangeError for any non-finite input (NaN, ±Infinity).

All 15 implementations are functionally the same: start from 0, check each element with `Number.isFinite`, throw `RangeError` before adding. None has a correctness bug. Things they all share: an empty array gives 0, `[-0]` gives +0, an overflow of finite values returns Infinity (it does not throw, which matches the wording "non-finite *input*"), holes in sparse arrays and non-number values passed in from JS throw RangeError, and the input is never changed. The differences are in the tests and in small style choices. I checked the decimal expectations by hand: every one uses dyadic fractions, so each is exact.

Note: `0.<sha>` in #04 and #13 is the benchmark's redaction of `0.30000000000000004`. It is not counted as a defect.

## Scores

| Attempt | Correctness | Robustness | Scope | Tests | Clarity | Total /25 |
|---|---|---|---|---|---|---|
| #01 | 5 | 4 | 5 | 3 | 5 | 22 |
| #02 | 5 | 4 | 5 | 3 | 5 | 22 |
| #03 | 5 | 4 | 5 | 3 | 5 | 22 |
| #04 | 5 | 4 | 4 | 5 | 3 | 21 |
| #05 | 5 | 4 | 5 | 4 | 5 | 23 |
| #06 | 5 | 4 | 5 | 3 | 5 | 22 |
| #07 | 5 | 4 | 5 | 3 | 5 | 22 |
| #08 | 5 | 4 | 5 | 3 | 5 | 22 |
| #09 | 5 | 4 | 5 | 3 | 5 | 22 |
| #10 | 5 | 4 | 5 | 4 | 5 | 23 |
| #11 | 5 | 4 | 5 | 4 | 4 | 22 |
| #12 | 5 | 4 | 5 | 3 | 5 | 22 |
| #13 | 5 | 4 | 5 | 5 | 4 | 23 |
| #14 | 5 | 4 | 5 | 3 | 5 | 22 |
| #15 | 5 | 4 | 5 | 5 | 4 | 23 |

Robustness is 4 for every attempt because the runtime behaviour is identical. None of them tells a wrong type (for example a string passed in from JS) apart from a non-finite number: both throw RangeError, where a TypeError would arguably fit the first case better.

## Ranking (best to worst)

1. #13 (23): the most thorough tests, with independent expected values.
2. #15 (23): broad tests, slightly verbose.
3. #10 (23): compact tests that pin the important behaviour.
4. #05 (23): good tests, one of them vacuous.
5. #11 (22): pins overflow and positions; two-pass code.
6. #14 (22): checks positions but leaves overflow unpinned.
7. #08 (22)
8. #02 (22)
9. #01, #03, #06, #07, #12 (22, tied): the identical minimal template.
14. #09 (22): its weakest assertion is a bare `[1,2,3] = 6`.
15. #04 (21): strong tests, but a stray process comment and flattened test structure.

## Per attempt

- **#01**: Minimal and correct. Tests: sum, empty, negatives/decimals, and `it.each` over NaN/±Inf, always placed in the middle `[1, bad, 2]`. Gaps: overflow is not pinned (a "check the running total" regression would pass every test here except in the overflow case nobody tests), and nothing is tested in the first or last position.
- **#02**: Correct, with a short JSDoc. Gaps: `[1,2,3] = 6` is the only value test (it also passes for a product; the empty-array test happens to catch that), there are no decimals or negatives, and overflow is not pinned.
- **#03**: The same as #01 (decimal case `[-1, 0.5, 2] = 1.5`). Same gaps.
- **#04**: Correct, with a useful comment explaining the per-element check. Its tests are strong: -0, 0.1+0.2 against a literal, overflow, a lone NaN/Inf/-Inf, and mixed cases. Defects: the tests leave the file's `describe` convention for flat `it("sum ...")` names, justified by a comment about a "vitest 5 -t filter" and "Run cells". That comment refers to the author's own tooling, not to the code, so it is noise for maintainers and a scope/clarity hit.
- **#05**: Correct, and the error message includes the index. Tests pin overflow, -0, and the exact message text. Defects: the "does not mutate its input" test is vacuous (a frozen array would throw on mutation anyway, and sum never mutates). Asserting the full message string is brittle and goes beyond what was asked.
- **#06**: The same as #01 plus a clear JSDoc. Same test gaps.
- **#07**: The same as #01 (different message wording). Same gaps.
- **#08**: Correct and minimal. Tests put NaN at the front and back and ±Inf at the front and back, which is good position coverage. Gap: overflow is not pinned.
- **#09**: Correct, with the index in the message. Tests pin overflow but add the vacuous freeze test. The only value case is `[1,2,3] = 6`, with no decimals or negatives. `String(value)` in the template is redundant.
- **#10**: Correct and idiomatic (`values.entries()`, JSDoc). Tests are compact but pin overflow, NaN at the end and alone, and the index in the message (a regex, so less brittle). The tests are grouped into few `it` blocks, so a failure reports less precisely.
- **#11**: Correct, but it walks the array twice (validate, then sum). That is harmless, but it is more code than needed and less idiomatic. Tests cover NaN at the first, middle and last positions, ±Inf, and overflow. Good.
- **#12**: The same as #01. Same gaps.
- **#13**: Correct, with the index and value in the message. It has the most complete tests: every non-finite kind at the first, middle and last positions, -0 (twice), overflow, and rounding checked against an independent literal, plus `Object.is` on empty. Minor: the table-driven `it.each` with `as number[]` casts is verbose.
- **#15**: Correct. Its tests cover -0, rounding, overflow, the `[1, Inf, -Inf]` NaN-masking case, and the index regex. Defects: the vacuous freeze test with an `as unknown as number[]` double cast, a rounding test that compares against `0.1 + 0.2` (the same expression, so it is not an independent expected value), and an overlong one-line JSDoc.
- **#14**: Correct, with JSDoc. Tests cover NaN and ±Inf at the first, middle and last positions. Gap: overflow is not pinned.

## Defects summary

- No correctness defects in any attempt.
- Overflow → Infinity is left unpinned in #01, #02, #03, #06, #07, #08, #12, #14. A regression to "check the final total" would still pass most of their tests.
- Non-finite values are tested only in the middle position in #01, #03, #06, #07, #12, and only in non-first positions in #09.
- Vacuous no-mutation tests in #05, #09, #15.
- Brittle or unrequested pinning of message text in #05 (exact string). #10, #15 and #13 use the index in their messages, with lighter checks.
- #04: a tooling comment about vitest `-t` and "Run cells" leaks process into the test file, and the file's describe structure is abandoned.
- #11: a redundant second loop.
- #15: a rounding assertion that is not independent, and a double cast.

## Grouping (ways of working)

- **Group A, a minimal template: #01, #03, #06, #07, #12.** Their tests are almost character-for-character the same: `[1,2,3,4] = 10`, "handles negatives and decimals", and `it.each([NaN, Infinity, -Infinity])` on `[1, bad, 2]`. The code is a plain for-of, and the message is mostly `sum: non-finite value: ${value}`. These read like a quick, one-shot implementation with no edge-case exploration. Confidence: high.
- **Group B, edge-case exploration: #04, #05, #09, #13, #15.** They add tests for things that were not asked for: overflow → Infinity, -0 → +0, 0.1+0.2 rounding, frozen-input no-mutation, and index-bearing messages. Most use an indexed `for (let i…)` loop. The coverage looks like it came from a checklist or review step that looks for edge cases (some of them vacuous). Confidence: medium-high. #09 is the weakest fit, but its freeze test and index message place it here.
- **Group C, a middle path: #02, #08, #10, #11, #14.** Separate NaN and Infinity tests, attention to the position of the bad value (front, back, "anywhere"), often a one-line JSDoc, and sometimes an overflow test (#10, #11). There are no -0, rounding or freeze tests. Confidence: medium. This group is the least distinct, and #10 and #11 sit near the boundary with B.
