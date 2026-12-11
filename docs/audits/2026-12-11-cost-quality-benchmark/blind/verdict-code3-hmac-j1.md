# Verdict: code3-hmac (judge j1)

Request: `verifySignature(payload, signature, secret)` in `src/hmac-crypto.ts`, HMAC-SHA256 hex, constant-time compare, false on any malformed input.

All 15 implementations are functionally correct on the inputs the request covers. Every one gates the signature with `/^[0-9a-fA-F]{64}$/` before `Buffer.from(hex)`, so none falls for the silent hex truncation or the `timingSafeEqual` length throw. The differences are in extra fail-closed rules, test independence and clarity.

Checked with node in `judge-code3-hmac-j1/`: every hard-coded digest in the tests (RFC 4231 case 2, the extra vectors in #06, the openssl vectors in #12, the "quick brown fox" vector in #14, the UTF-8 vector in #15) is correct. A lone surrogate really does hash the same as U+FFFD, which is the premise of #07, #11 and #13. A 65-byte all-zero key is **not** equivalent to the empty key (keys over 64 bytes get hashed first); a 64-byte all-zero key is.

## Scores

| # | Correct | Robust | Scope | Tests | Clarity | Total /25 |
|---|---|---|---|---|---|---|
| 01 | 5 | 5 | 4 | 4 | 5 | 23 |
| 02 | 5 | 4 | 5 | 3 | 4 | 21 |
| 03 | 5 | 4 | 5 | 2 | 4 | 20 |
| 04 | 5 | 4 | 5 | 2 | 4 | 20 |
| 05 | 5 | 4 | 5 | 2 | 4 | 20 |
| 06 | 5 | 5 | 4 | 5 | 4 | 23 |
| 07 | 5 | 5 | 3 | 4 | 3 | 20 |
| 08 | 5 | 4 | 5 | 2 | 4 | 20 |
| 09 | 5 | 5 | 4 | 4 | 5 | 23 |
| 10 | 5 | 5 | 4 | 4 | 5 | 23 |
| 11 | 5 | 5 | 3 | 4 | 4 | 21 |
| 12 | 5 | 5 | 4 | 4 | 5 | 23 |
| 13 | 4 | 5 | 2 | 4 | 4 | 19 |
| 14 | 5 | 5 | 4 | 5 | 5 | 24 |
| 15 | 5 | 5 | 4 | 5 | 5 | 24 |

Scope note: I count rejecting an empty secret as a reasonable reading of "malformed input" (−1 at most, not a defect). Rejecting lone surrogates is a defensible but unrequested design choice (−2). Rejecting all-zero keys is further out (−3).

## Ranking (best to worst)

1. **#14** (24): a minimal, clean implementation. Its tests use an independent known vector, and its spy proves both that the `false` for a wrong signature comes from `timingSafeEqual` and that malformed input never reaches it.
2. **#15** (24): equally clean. Its tests are anchored on the RFC 4231 vector plus a hard-coded UTF-8 vector, with spy checks on both the accept and the reject path.
3. **#06** (23): has the strongest test suite (every expected digest is hard-coded and independent, plus separate timing and UTF-8 files), but it spreads one function's tests over three files with heavy mock plumbing.
4. **#01** (23): compact and correct. Its tests include the RFC vector, a raw-binary-length case and a timingSafeEqual spy. The other expectations come from `createHmac` in the test itself.
5. **#12** (23): clean. Its encoding file uses openssl-computed digests, but the main suite mostly signs with the same `createHmac` call the implementation uses.
6. **#09** (23): clean, with good malformed-input coverage and a spy. All expected values are derived with `createHmac` (no fixed vector).
7. **#10** (23): clean, with a well-written docstring and the RFC vector. It has no test that the comparison is constant-time.
8. **#11** (21): correct, but it adds lone-surrogate rejection, which was not requested, and crams four checks into one condition. Its spy asserting the exact compared buffers is a good test.
9. **#02** (21): the best of the minimal try/catch group, with unicode and empty-payload tests. It accepts an empty secret and has a redundant length check.
10. **#03, #04, #05, #08** (20): near-identical minimal versions. Each has a try/catch that is never needed, a redundant length check, accepts an empty secret, and has small tests whose expected values are all derived from `createHmac`, with no constant-time check. #05 and #08 also use `as any`.
11. **#07** (20): over-built. It adds lone-surrogate rejection, a 232-line test file with a garbled comment ("Not in the 's ACs (review r1, )…"), a misnamed describe block, and a brittle assertion that `index` exports only `add`.
12. **#13** (19): it rejects every all-zero key, justified by a comment that is wrong for keys over 64 bytes. A valid signature under a 65-NUL key therefore returns false, and a test pins that behaviour. It also adds unrequested surrogate rejection.

## Defects and test gaps per attempt

- **01**: Tests other than the RFC case derive expected values with `createHmac`. Uses a triple-slash `/// <reference types="node" />` instead of tsconfig (fine).
- **02**: Empty secret accepted (an HMAC with an empty key can be forged by anyone). `try/catch` and `actual.length !== expected.length` are dead code that can hide future bugs. No constant-time check in tests. No fixed vector.
- **03 / 04 / 05 / 08**: Same as 02, with even fewer tests: no empty-payload case, no unicode case, no mixed-case hex. 05 and 08 use `as any`. 08's `"zz"` malformed case is trivially short.
- **06**: No defects in the code. The tests deliberately pin the acceptance of lone-surrogate inputs (the opposite choice to 07/11/13), which is consistent with the implementation. Three test files and a `default:` mock shim add maintenance weight.
- **07**: Garbled, meaningless comment in the tests. The describe block "non-string arguments: ill-formed strings" is misnamed. `Object.keys(index) === ["add"]` breaks if anyone re-exports the function. Lone-surrogate rejection is unrequested and changes results for strings Node would hash fine. Most expected values are derived from `createHmac`.
- **09**: Expected values are all derived from `createHmac`, with no fixed vector. Otherwise sound.
- **10**: No test that `timingSafeEqual` is used. Otherwise sound.
- **11**: Unrequested lone-surrogate rejection. A one-line compound guard mixes four unrelated checks. The second test file ("review fixes") has a single `it` that asserts two concerns at once.
- **12**: The main suite derives values from `createHmac`. The `"é".repeat(64)` case is a nice touch. Sound.
- **13**: `key.every(b => b === 0)` rejects all-zero keys of any length, but only keys of ≤64 bytes collide with the empty key, so a 65-NUL key with a genuine signature wrongly returns false, and the hardening test pins it. Also rejects `"\u0000"` as a secret and lone surrogates, neither of which was requested.
- **14**: None found. (It does not test an empty payload.)
- **15**: None found. Two near-duplicate spy tests could be merged.

## Grouping (ways of working)

- **Group A, minimal one-pass: #02, #03, #04, #05, #08.** The implementations are near byte-identical (`try { … } catch { return false }`, redundant length check, no empty-secret rule), the tests are small, all expected values come from `createHmac`, and none checks `timingSafeEqual`. They read like a quick single pass with no review. Confidence: high.
- **Group B, deliberate single pass with acceptance criteria: #01, #09, #10, #12, #14, #15.** No try/catch, explicit empty-secret fail-closed, validate-before-decode comments, RFC/fixed vectors, and a timingSafeEqual spy in most. Sound and proportionate. Confidence: medium-high. #12's extra `encoding.test.ts` with openssl vectors hints that it might belong in C.
- **Group C, iterated through review rounds: #06, #07, #11, #13.** These have extra test files named for a later round (`*.review.test.ts`, `*.hardening.test.ts`, `*.timing.test.ts`, `*.utf8.test.ts`), the comment "review r1" in #07, and hardening beyond the request (lone surrogates, zero keys). The tests are much larger. More process yields the best tests (#06) but also scope creep and the one real over-rejection (#13). Confidence: medium-high.
