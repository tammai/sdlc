# Verdict: code3-sum (judge j1)

Request: add `sum(values: number[])` that adds every value and throws a `RangeError` for any non-finite input (NaN or ±Infinity).

## How I checked

All 15 implementations are the same core algorithm: a loop with a `Number.isFinite` check on each element, then `+=`. #11 uses two passes (validate everything, then add). I ran the logic in node (scratch folder `judge-code3-sum-j1/`) to confirm the following:

- Every hand-computed expected value is exact in IEEE doubles: `[-1,0.5,2.5]=2`, `[-1,0.5,2]=1.5`, `[-5,2.5,0.5]=-2`, `[-1,0.5,0.25]=-0.25`, `sum([-0])` is `+0`, and `[MAX_VALUE, MAX_VALUE]` gives `Infinity`.
- **Key discriminating mutant:** I tried a plausible regression that checks only the final total (`reduce`, then `if (!Number.isFinite(total)) throw`). It still throws on every NaN/±Infinity case that the suites test, including `[Infinity, -Infinity]`. Only an "overflow of finite values returns Infinity" test catches it. The request is about non-finite *input*, so overflow returning Infinity is the correct reading. Suites that lack that test do not lock in the requested input-based behaviour.
- A string smuggled in through `any` gets a RangeError from `Number.isFinite` in every attempt. That is sensible.
- `0.<sha>` in #04 and #13 comes from the bench redaction. It replaced `0.30000000000000004`, so I did not count it as a defect.

No attempt has a correctness or scope defect in the code. The differences are in the tests and in the writing.

## Score table

| # | Correctness | Robustness | Scope | Test quality | Clarity | Total /25 |
|---|---|---|---|---|---|---|
| 01 | 5 | 5 | 5 | 3 | 5 | 23 |
| 02 | 5 | 5 | 5 | 3 | 5 | 23 |
| 03 | 5 | 5 | 5 | 3 | 5 | 23 |
| 04 | 5 | 5 | 5 | 5 | 3 | 23 |
| 05 | 5 | 5 | 5 | 5 | 5 | 25 |
| 06 | 5 | 5 | 5 | 3 | 5 | 23 |
| 07 | 5 | 5 | 5 | 3 | 5 | 23 |
| 08 | 5 | 5 | 5 | 3 | 5 | 23 |
| 09 | 5 | 5 | 5 | 4 | 4 | 23 |
| 10 | 5 | 5 | 5 | 5 | 5 | 25 |
| 11 | 5 | 5 | 5 | 4 | 4 | 23 |
| 12 | 5 | 5 | 5 | 3 | 5 | 23 |
| 13 | 5 | 5 | 5 | 5 | 4 | 24 |
| 14 | 5 | 5 | 5 | 3 | 5 | 23 |
| 15 | 5 | 5 | 5 | 5 | 4 | 24 |

## Ranking (best to worst)

1. **#05** (25)
2. **#10** (25)
3. **#13** (24)
4. **#15** (24)
5. **#08** (23)
6. **#14** (23)
7. **#09** (23)
8. **#11** (23)
9. **#04** (23)
10. **#02** (23)
11. **#01** (23)
12. **#03** (23)
13. **#06** (23)
14. **#07** (23)
15. **#12** (23)

Ties at 23 are broken by how many plausible regressions the tests would catch: non-finite values at the first or last position, and the overflow case. Clarity breaks the remaining ties.

## Per attempt

- **#01:** Clean, minimal code with a helpful error message. It has an `it.each` over NaN and ±Infinity and a negatives/decimals case.
  - The bad value is only ever in the middle position.
  - No overflow test, so the final-total mutant passes.
- **#02:** Same code, plus a one-line JSDoc. It has three tests and covers ±Infinity at both ends.
  - Two behaviours are folded into one `it` (sum and empty array).
  - No negatives or decimals.
  - No overflow test.
- **#03:** Identical to #01 apart from the decimal case. Same gaps: bad value only in the middle, no overflow test.
- **#04:** Thorough tests: each non-finite kind alone, mixed `[Infinity,-Infinity]`, -0, float rounding, and overflow. The in-code comment explaining the per-element check is useful.
  - It drops the file's `describe` convention for flat `it("sum …")` names.
  - A comment about "vitest 5's -t filter" and "Run cells" refers to tooling outside the repo. It is noise for a reader.
- **#05:** Includes the index in the error message, which helps the caller and changes no results. It tests each kind, overflow, the exact message, a frozen input, and -0. This is the best balance of coverage and readability.
  - Minor: the exact-string message assertion is a little brittle.
- **#06:** #01's code with a short JSDoc. Same tests and same gaps (middle position only, no overflow).
- **#07:** Same as #01 with a different message. Same gaps.
- **#08:** Covers NaN at both ends and ±Infinity at both ends with clear names.
  - No overflow test.
  - No negative values.
- **#09:** Index in the message, plus overflow and frozen-input tests.
  - `String(value)` in the template is redundant.
  - No negatives or decimals.
  - The bad value is never in the first position.
- **#10:** Compact, idiomatic `values.entries()` loop with a JSDoc. The tests cover NaN alone and at the end, the index in the message, both infinities, and overflow. Strong tests for their size.
  - The message names the index but not the value.
- **#11:** Correct and well tested: NaN at three positions, both infinities, overflow.
  - The two-pass design loops twice with no benefit, which makes it slightly less simple.
- **#12:** Same as #01 with a different decimal case. Same gaps.
- **#13:** The most exhaustive suite: every kind at first, middle, and last; -0; overflow; rounding; and `Object.is` on the empty result. The code includes the index and the value in the message.
  - The tests are verbose, with three near-identical `it.each` tables and `as number[]` casts.
- **#15:** Rich suite: mixed infinities, -0, rounding, overflow, frozen input, index in the message.
  - The one-line JSDoc is long.
  - Each kind is tested at only one position.
- **#14:** Both positions are covered for NaN and the infinities, and the JSDoc is clean.
  - No overflow test.
  - No negatives.

## Defects found (all are test gaps or style; no code defects)

- No overflow test, so a final-total check is indistinguishable: #01, #02, #03, #06, #07, #08, #12, #14.
- Non-finite value only ever in the middle position, so a loop that skips the first or last element's check survives: #01, #03, #06, #07, #12.
- Leaked tooling comment and a convention break (flat tests): #04.
- Redundant `String(value)`: #09.
- Needless second pass: #11.
- Error message omits the offending value: #10, which is cosmetic.

## Grouping (ways of working)

- **Group A, minimal template:** #01, #03, #06, #07, #12.
  - The implementations are nearly identical.
  - The test files have the same four tests ("adds every value", "returns 0 for an empty array", "handles negatives and decimals", `it.each([NaN, Infinity, -Infinity])` with `[1, bad, 2]`).
  - No edge-case pinning beyond the request.
  - Confidence: high.
- **Group B, moderate, request-driven tests:** #02, #08, #10, #11, #14.
  - Hand-written cases with several assertions per `it`.
  - Bad values tested at different positions.
  - One-line JSDoc summaries are common.
  - Overflow is sometimes pinned.
  - No -0, rounding, or mutation tests.
  - Confidence: medium.
- **Group C, exhaustive edge-case pinning:** #04, #05, #09, #13, #15.
  - Tests go past the request: overflow returns Infinity, -0 becomes +0, float rounding is kept, frozen input is not mutated, the error message names the index.
  - Several of them use an indexed `for` loop and put the index in the message.
  - This looks like a process that systematically lists edge cases or reviews them.
  - Confidence: medium-high.
- **Borderline:** #10 and #11 pin overflow and index-in-message (C traits) but have B's compact style. #09 has C's extras but a thinner set of cases.
