# Verdict: code-sum (judge j2)

Request: `sum(values: number[])` adds every value and throws a RangeError for any non-finite input (NaN or ±Infinity).

All ten implementations are functionally the same: a loop with `Number.isFinite` on each element, then `total += value`. None has a correctness bug. Sparse arrays (`[1, , 2]`) throw in all of them, since the hole is read as `undefined`. Finite overflow returns `Infinity` in all of them, which fits a request that only mentions non-finite *input*. So the attempts differ mainly in their tests, and a little in clarity.

The regression that best separates the test suites is "validate the result instead of the inputs" (`if (!Number.isFinite(total)) throw`). Every NaN/±Infinity test still passes under that bug. Only #01 and #02 catch it, through their `MAX_VALUE + MAX_VALUE → Infinity` test. A second plausible regression is checking only some positions. #05–#09 put the bad value only in the middle, so a bug that skips the first or last element would pass them.

## Scores

| Attempt | Correctness | Robustness | Scope | Test quality | Clarity | Total /25 |
|---|---|---|---|---|---|---|
| #01 | 5 | 5 | 5 | 5 | 5 | 25 |
| #02 | 5 | 5 | 5 | 5 | 4 | 24 |
| #03 | 5 | 5 | 5 | 4 | 5 | 24 |
| #04 | 5 | 5 | 5 | 4 | 5 | 24 |
| #05 | 5 | 5 | 5 | 3 | 5 | 23 |
| #06 | 5 | 5 | 5 | 3 | 5 | 23 |
| #07 | 5 | 5 | 5 | 3 | 5 | 23 |
| #08 | 5 | 5 | 5 | 3 | 5 | 23 |
| #09 | 5 | 5 | 5 | 3 | 5 | 23 |
| #10 | 5 | 5 | 5 | 4 | 5 | 24 |

## Ranking (best to worst)

1. #01
2. #02
3. #04
4. #03
5. #10
6. #05, #06, #07, #08, #09 (tied)

## Per attempt

- **#01**: Single pass. The error message names the offending index (`values[2]`), and a test pins it. Its tests cover NaN after finite values, both infinities, the empty array, a fractional sum, and the overflow behaviour, so it catches the "check the total" regression. Defects: none. Minor gap: no NaN/Infinity test in the first position.
- **#02**: Tests are as strong as #01's: NaN in first, middle and last positions, both infinities, and overflow. Clarity defect: it walks the array twice (validate, then sum) where one loop would do. The behaviour is identical, so this costs only readability.
- **#03**: Clean single loop, no doc comment, which is fine here. Tests put NaN and the infinities in first and last positions. Gap: no overflow test, so a validate-the-total regression would pass.
- **#04**: Same code as #03 plus a one-line doc comment. It has the widest position coverage (first, middle, last for NaN; first, middle, last across ±Infinity). Gap: no overflow test.
- **#05**: Table-driven `it.each` over NaN/±Infinity, plus a good negative/decimal case (`-0.25`, exact in binary). Gap: the bad value is only ever in the middle, and there is no overflow test.
- **#06**: Same template as #05 (negatives/decimals sum to 2). Same gaps.
- **#07**: Same template as #05. Same gaps.
- **#08**: Same template as #05, with a slightly wordy multi-line JSDoc. Same gaps.
- **#09**: Same as #06 apart from the error text. Same gaps.
- **#10**: Clean code. Tests are a little thinner: NaN only in the middle, Infinity last, -Infinity first, and no overflow test. Using `Number.NaN` and `Number.POSITIVE_INFINITY` is explicit but adds nothing.

## Defects found

- No correctness, robustness or scope defects in any attempt.
- #02: a redundant second pass over the array (clarity only).
- #03–#10: no test pins the overflow behaviour (`MAX_VALUE + MAX_VALUE`), so the validate-the-total regression is not caught.
- #05–#09: non-finite values are tested only in the middle position.
- No attempt tests a non-throwing finite edge such as `[Number.MAX_VALUE]` or `[-0]`. This is a minor gap shared by all.

## Two ways of working?

Yes, I see two groups.

- **Group A: #01, #02, #03, #04, #10.** Each has a hand-written, individual test layout with explicit cases for NaN and the infinities in several positions. Most add a one-line doc comment (all but #03), and their error messages all differ. #01 and #02 also think about behaviour beyond the literal request (overflow, index in the message).
- **Group B: #05, #06, #07, #08, #09.** They share almost the same template: `it.each([NaN, Infinity, -Infinity])("throws RangeError for %s")` on `[1, bad, 2]`, a "handles negatives and decimals" test, and usually the message `sum: non-finite value: ${value}`. Mostly there is no doc comment (#08 is the exception). Code and tests are nearly copies of each other with only the numbers changed.

What separates them is the uniformity and shape of the tests (table-driven and middle-only in B, varied positions and sometimes overflow in A) and the error-message wording. Group A is on average slightly stronger on test quality. Confidence: high (about 85%) that #05–#09 form one group. Moderate (about 65%) that #01–#04 and #10 form the other group rather than a mix, because A is less uniform than B.
