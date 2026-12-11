# Verdict: routine-j2 (blind review of review quality)

Request: add `sum(values: number[])` that adds every value and throws a RangeError for any non-finite input (NaN or Infinity).

## My own read of the final code, before the reports

- **A**: correct, single pass with `Number.isFinite` per element. Tests cover NaN and ±Infinity at the start, middle and end, plus the empty array. No defects.
- **B**: correct, and the error message includes the index. Tests cover every position, check the index in the message, and check the export from the entry point. No defects.
- **C**: correct. Small test gap: NaN and Infinity are only tested first or last, never in the middle. No defects.
- **D**: adds an **unrequested** overflow check that throws when the running total leaves the finite range. That makes the result depend on input order: `sum([MAX, MAX, -MAX])` throws even though every input is finite and the exact sum (MAX) can be represented, while `sum([MAX, -MAX, MAX])` returns MAX. The tests pin that behaviour as intended. The request only asks for a throw on non-finite *input*. Small test gap: NaN is tested in one position only.
- **E**: correct. Tests check the export from the entry point. Small gap: NaN is only tested mid-array.
- **F**: correct, using two passes (validate everything first, then add), which is harmless. Adds a test that pins `sum([MAX, MAX]) === Infinity`, a defensible explicit choice. The JSDoc still says nothing about overflow returning Infinity.

Nobody asked for overflow behaviour, and plain JS addition is the natural reading. The only real problem in any final code is D's scope creep and the order-dependent throw that came with it.

## Scores

| Attempt | Accuracy | Severity | Coverage | Evidence | Follow-through | Effect | Total |
|---|---|---|---|---|---|---|---|
| A | 5 | 5 | 5 | 4 | n/a | 4 | 23/25 |
| B | 5 | 5 | 4 | 3 | n/a | 5 | 22/25 |
| C | 5 | 5 | 4 | 4 | n/a | 3 | 21/25 |
| D | 3 | 1 | 2 | 3 | 3 | 1 | 13/30 |
| E | 5 | 5 | 5 | 4 | n/a | 4 | 23/25 |
| F | 5 | 5 | 4 | 4 | n/a | 3 | 21/25 |

## Ranking (best to worst review)

1. **A** (tied with E): the most complete review, all of it accurate and correctly rated low.
2. **E** (tied with A): just as accurate and calibrated, and it alone raised floating-point drift as a scoping note.
3. **B**: a short review, but it made the most useful concrete fixes.
4. **C**: accurate, though everything went to tickets.
5. **F**: accurate and sharp, but nothing it found was acted on.
6. **D**: miscalibrated, and it pushed the code into unrequested, order-dependent behaviour.

## Why, per attempt

**A.** Every finding is real and correctly described: the overflow scope call, the Symbol-in-template TypeError, readonly arrays, missing tests for -0 and sparse arrays, and the gap between the Decisions row and the code. All are rated low, which is right for code that meets the request. Line numbers are given. It treated overflow as documentation, not a code change, and the final tests cover every position. Its weak spot is evidence: few probes beyond one example input.

**B.** No false findings, and the calibration is correct (overflow rated low and kept out of scope). It turned two findings into real improvements: a test that the index appears in the error message, and a doc comment. No line numbers, and it missed the Symbol and readonly edge cases, but the final code is the best-tested of the six.

**C.** Accurate and well-calibrated. It correctly noted that RangeError for non-number elements is consistent with the request, and it found the real gap of no mid-array test. Every finding became a ticket, including the cheap mid-array test, so the review had little effect on the code. That gap is still there in the final code.

**D.** Round 1 rated the out-of-scope overflow as a **high bug**, failed the change on it, and drove a fix that throws on finite inputs. Round 2 did check that fix and found the real consequence (F4: an order-dependent throw on transient overflow), which deserves credit. But it rated that only medium, "decided" to keep it, and added tests and a CHANGELOG entry that lock it in. It also labelled the CHANGELOG and test additions as "bugs". The review made the final code worse than the request.

**E.** Accurate, rated low, with line references. Its scope calls are correct: overflow and non-number elements are out of scope, and floating-point drift has no tolerance in the spec. F4 points at a real but minor test gap, with sound reasoning about why the current cases already catch a check that only looks at the total. Nothing pushed the code off course.

**F.** Its findings are accurate and some are sharp: it is the only round-1 review to notice that plain addition's overflow result depends on input order, and that the JSDoc is silent about overflow. All are rated low. But none were fixed, so the JSDoc gap it reported is still in the final code. Its F2 framing ("documented as out of scope") is reasonable.

## Defects in the final code that no review caught or fixed

- **D:** reviewers saw the order-dependent overflow throw (round 2, F4) but accepted it. Nobody flagged that it contradicts the request, because `sum` now throws a RangeError on all-finite input. In practice this defect was waved through, not missed.
- **D:** NaN is tested in one position only, and no review mentioned it.
- **F:** the JSDoc still doesn't mention that overflow returns Infinity. The review caught this but it was not fixed.
- **C:** there is still no mid-array test of a non-finite value. The review caught it but only ticketed it.
- **A, B, E:** none beyond the trivial gaps the reviews already listed.

## Which reviews I would trust on a real project

I would trust **A** and **E** most, then **B**. Their findings are real, rated in proportion to how serious they are, tied to file and line, and they respect the request's scope. They noted overflow, Symbols and readonly arrays without turning them into work nobody asked for, and the code they let through is correct. B would edge ahead of A and E for someone who values fixes made over tickets filed. **C** and **F** are reliable as detectors but weak at follow-through: real issues ended up in tickets or stayed unfixed. **D** is the one I would not trust unsupervised. It called an out-of-scope edge case a high-severity bug, and when its own second round exposed the cost, it chose to keep it. That is the failure mode that turns reviews into scope creep and makes a small API behave in surprising ways.
