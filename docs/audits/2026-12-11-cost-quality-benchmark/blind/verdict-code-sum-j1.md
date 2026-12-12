# Verdict: blind code review "code-sum-j1" (sum)

All ten attempts implement the request correctly: each walks the array, throws a `RangeError` on the first value for which `Number.isFinite` is false, and otherwise returns the running total (0 for `[]`). I ran both loop shapes in node: sparse holes (`[1,,2]`) and non-number values from untyped callers (`["1", 2]`) throw `RangeError`. Overflow of finite inputs (`[MAX_VALUE, MAX_VALUE]`) returns `Infinity`. Every decimal test value is exact in binary floating point, so no test is flaky. The attempts therefore differ mainly in their tests and a little in clarity.

## Scores

| Attempt | Correctness | Robustness | Scope | Test quality | Clarity | Total /25 |
|---|---|---|---|---|---|---|
| #01 | 5 | 5 | 5 | 5 | 5 | **25** |
| #02 | 5 | 5 | 5 | 5 | 4 | **24** |
| #04 | 5 | 5 | 5 | 4 | 5 | **24** |
| #08 | 5 | 5 | 5 | 4 | 5 | **24** |
| #03 | 5 | 5 | 5 | 4 | 4 | **23** |
| #05 | 5 | 5 | 5 | 4 | 4 | **23** |
| #06 | 5 | 5 | 5 | 4 | 4 | **23** |
| #07 | 5 | 5 | 5 | 4 | 4 | **23** |
| #09 | 5 | 5 | 5 | 4 | 4 | **23** |
| #10 | 5 | 5 | 5 | 3 | 5 | **23** |

## Ranking (best to worst)

1. #01
2. #02
3. #04
4. #08
5. #03
6. #05
7. #06
8. #07
9. #09
10. #10

I broke ties by test strength first, then clarity. Attempts #05, #06, #07 and #09 are effectively interchangeable.

## Per attempt

- **#01.** This is the best of the set. The error names the offending index (`values[2]`), and a test pins that message. It tests NaN after finite values, both infinities, and the empty array, and it pins overflow to `Infinity`, which documents that only inputs are checked. Defects: none. `entries()` destructuring is slightly heavier than a plain loop, but it earns its keep with the index.
- **#02.** The tests are strong: NaN at the start, middle and end, both infinities, and an overflow test. The code validates in one pass and sums in a second. The result is identical, but the second loop is redundant. Defects: two passes where one would do. There is no test with negatives or fractions.
- **#04.** The code is clean and has a doc comment. The tests cover NaN and ±Infinity in first, middle and last positions. Gaps: nothing tests negatives or the overflow behaviour.
- **#08.** This is the only attempt in its group with a doc comment. The tests are the shared `it.each` set: NaN, Infinity and -Infinity in the middle position only, plus negatives and decimals. Gaps: a bad value is only ever in the middle position, and the overflow behaviour is untested.
- **#03.** The code is correct but has no doc comment on the new export. The tests cover NaN and ±Infinity at the start and end. Gaps: no negatives and no overflow test.
- **#05, #06, #07, #09.** These are near-identical to #08 but have no doc comment. The tests differ only in the decimals case (`-0.25`, `2`, `1.5`, `2`), all exact. They have the same gaps as #08.
- **#10.** The code is clean and has a doc comment. Its tests are the thinnest: NaN in one position only, and one integer sum case combined with the empty-array case in a single `it`. Gaps: no negatives or fractions, NaN is tested in only one position, and overflow is untested.

## Defects found (all minor)

- **No functional defects in any attempt.**
- **Error messages that show the value can mislead (all but #01).** Interpolating the value, as in `got ${value}`, prints `got 1` for a string `"1"` passed from untyped JS, and `got undefined` for a sparse hole. #01's index-based message avoids this.
- **Redundant pass (#02).** It loops over the array twice.
- **Overflow untested (all but #01 and #02).** None of the other attempts tests that finite inputs summing to `Infinity` return `Infinity` rather than throw. A plausible "also check the total" change would go unnoticed.
- **Bad value tested in one position only (#05–#10).** #05 to #09 place it in the middle only. #10 tests NaN in one position only. A regression that only checks the first element (`values[0]`) would make the #05 to #09 tests fail, because `[1, bad, 2]` would then return NaN or ±Infinity instead of throwing, so that regression is caught. A regression that skips the last element would not be caught by #05 to #09. #10 catches it only for +Infinity.
- **No doc comment on the public export (#03, #05, #06, #07, #09).**

## Two ways of working?

I see two groups with fairly high confidence (about 80%):

- **Group A: #05, #06, #07, #08, #09.** The test files are templated alike: `adds every value` [1,2,3,4] → 10, `returns 0 for an empty array`, `handles negatives and decimals`, and `it.each([NaN, Infinity, -Infinity])` with the bad value at `[1, bad, 2]`. The implementation is the same single loop. The error message is mostly `sum: non-finite value: ${value}` (#06 differs). There is usually no doc comment (#08 is the exception). The style is compact and uniform, which suggests a fixed habit or the same template.
- **Group B: #01, #02, #03, #04, #10.** The tests are hand-written per case: separate NaN and ±Infinity tests, the bad value placed in several positions, and in #01 and #02 an explicit overflow test. Most have a one-line `/** ... */` doc comment (#03 has none). The error messages and code shapes vary more (an index in #01, two passes in #02). On average these attempts think harder about edge cases.

What separates the groups is the shape of the tests (`it.each` in the middle position only, plus a negatives/decimals case, versus positional NaN and Infinity checks and sometimes an overflow test). Group B holds the top three. The groups are close on average (B 23.8, A 23.2), because every implementation is correct.
