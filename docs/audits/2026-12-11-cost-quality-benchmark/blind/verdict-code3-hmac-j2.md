# Verdict: code3-hmac (judge j2)

Request: `verifySignature(payload, signature, secret)` in `src/hmac-crypto.ts`, HMAC-SHA256 hex, constant-time compare, false on any malformed input.

How I checked it: I read all 15 diffs. With node, I recomputed every hardcoded digest in the tests (#06, #12, #14, #15 and the RFC 4231 case 2 vector), and they all match. I also checked the lone-surrogate regexes (#07, #11, #13) and the claim in #13 that an all-zero key equals the empty key. That claim holds for keys up to 64 bytes and is false for 65 or more bytes.

All 15 implementations share one core, and it is correct: a type guard, `/^[0-9a-fA-F]{64}$/` checked before `Buffer.from(hex)`, and `timingSafeEqual` on two 32-byte buffers. The attempts differ in three ways: extra rejection rules, the try/catch wrapper, and the tests.

## Scores

| Attempt | Correctness | Robustness | Scope | Tests | Clarity | Total /25 |
|---|---|---|---|---|---|---|
| #01 | 5 | 5 | 4 | 5 | 5 | **24** |
| #14 | 5 | 5 | 4 | 5 | 5 | **24** |
| #06 | 5 | 5 | 4 | 5 | 4 | **23** |
| #09 | 5 | 5 | 4 | 4 | 5 | **23** |
| #10 | 5 | 5 | 4 | 4 | 5 | **23** |
| #15 | 5 | 5 | 4 | 5 | 4 | **23** |
| #12 | 5 | 5 | 4 | 4 | 4 | **22** |
| #02 | 5 | 4 | 5 | 3 | 4 | **21** |
| #03 | 5 | 4 | 5 | 3 | 4 | **21** |
| #04 | 5 | 4 | 5 | 3 | 4 | **21** |
| #05 | 5 | 4 | 5 | 3 | 4 | **21** |
| #08 | 5 | 4 | 5 | 3 | 4 | **21** |
| #11 | 5 | 5 | 3 | 3 | 3 | **19** |
| #07 | 5 | 5 | 2 | 4 | 2 | **18** |
| #13 | 4 | 5 | 2 | 4 | 3 | **18** |

Scope note: an empty secret is defensible as "malformed input", so rejecting it costs only 1 point. Rejecting lone surrogates, or all-zero keys, changes the result for inputs that a Node signer would sign and accept, so those rules cost more.

## Ranking (best to worst)

1. #01 = #14 (24)
2. #06, #09, #10, #15 (23)
3. #12 (22)
4. #02 (21; its tests are slightly broader than the rest of this tier), then #03, #04, #05, #08 (21)
5. #11 (19)
6. #07 = #13 (18)

## Per attempt

- **#01**: The implementation is clean and small, and it refuses an empty secret. Its tests use the RFC 4231 vector, cover mixed-case hex, check 64-character non-hex inputs (with a length assertion), test non-string input in every argument position, and spy on `timingSafeEqual` to check for two 32-byte buffers.
  - Defects: none of note. It uses `/// <reference types="node" />` instead of editing tsconfig, which is fine.
  - Gaps: no test that a malformed signature skips the compare. Most negative oracles come from `createHmac`, which is acceptable because the RFC vector anchors them.
- **#14**: Its oracle is a known vector (the Wikipedia "quick brown fox" HMAC, which I verified). It is the only attempt that asserts the `false` for a well-formed wrong signature comes from `timingSafeEqual` itself (`mock.results`), and that a malformed signature is never compared. It also tests a non-ASCII secret.
  - Defects: none.
  - Gaps: only a handful of non-string cases, and the tests do not check that a mixed-case signature is accepted.
- **#06**: It has the strongest independent oracles: every expected digest is hardcoded, and all of them are correct. Its edge-case coverage is wide (NUL, lone surrogates without throwing, a 1M-character signature, latin1 compared with UTF-8). The implementation is minimal and well commented.
  - Defects: the tests are spread over three files (main, timing, utf8). That is more than the request needs and makes them harder to read.
- **#09**: The implementation is tight and correct. Its tests cover the main cases and include a `timingSafeEqual` spy.
  - Gaps: no known vector, so every oracle is `createHmac` (the same algorithm in the test). The non-throw check covers only the payload position.
- **#10**: The doc comment is clear, and the tests use the RFC vector. Non-string input is tested in every position, wrong-length and non-hex inputs are tested separately, and the tests also cover tampered payload and wrong secret.
  - Gaps: nothing checks that a constant-time compare is used at all. If the code changed to `===` on hex strings, the tests would still pass.
- **#15**: The tests are solid: the RFC vector, a hardcoded UTF-8 vector for both payload and secret, flips of the first and last digit, and a spy.
  - Defects: the two timing tests are near-duplicates, and the tests use non-null `!` assertions.
  - Gaps: no test that a malformed signature skips the compare.
- **#12**: It has the RFC vector plus two digests produced with openssl in a separate file, and all of them are correct. The code is minimal.
  - Defects: the second test file is small and could have stayed in the main file. The timing test calls `verifySignature` but never asserts its return value.
- **#02**: A minimal, correct implementation, with the try/catch and the length check that the other group-A attempts also have. Its tests are a little broader than its siblings' (UTF-8 and empty payload).
  - Defects: the try/catch would silently turn a future bug into `false`. The `actual.length !== expected.length` check can never fail once the regex has passed.
  - Gaps: no independent vector and no constant-time check.
- **#03, #04, #05, #08**: The implementation is the same in all four, and the test files are near-copies of each other. They have the same defects as #02 (a try/catch that masks bugs, a redundant length check), and #05 and #08 cast with `as any`.
  - Gaps: no known vector, no `timingSafeEqual` check, no test of the empty payload or the empty secret, and few non-string cases. A regression to a non-constant-time compare would pass all of them.
- **#11**: It rejects lone surrogates in the payload or secret, which the request did not ask for. A Node signer would sign such a payload, so a genuine signature now fails. The empty-secret check, the hex check and the two surrogate checks share one long condition line. The extra test file is named `hmac-crypto.review.test.ts` with `describe("verifySignature review fixes")`, which is a leftover from the process, and its single `it` mixes two unrelated assertions.
- **#07**: It rejects lone surrogates as well (scope creep), and the test file runs to 232 lines. That file contains a garbled leftover comment (`// Not in the 's ACs (review r1, ): the name starts with 's so its run command covers it.`) and a `describe` name chosen so that a test filter would match it. A test pins `Object.keys(index)` to `["add"]`, which is unrelated to the request and fragile. The implementation itself is correct and well explained.
- **#13**: It rejects lone surrogates and any all-zero key. The stated reason ("HMAC zero-pads keys") holds only up to 64 bytes. Keys longer than the block size are hashed first, so a key of 65 NULs is a real key (I checked that its digest differs from the empty-key digest), yet the code rejects it and a test asserts that rejection. That is a small correctness error that the test then locks in. The `hmac-crypto.hardening.test.ts` file is another leftover from the process.

## Defects found (summary)

- Try/catch that would hide future bugs, plus a length check that can never fail: #02, #03, #04, #05, #08.
- No check that a constant-time compare is used: #02, #03, #04, #05, #08, #10.
- No independent known-answer vector (every oracle is `createHmac` in the test): #02, #03, #04, #05, #08, #09, #11.
- Unrequested rejection of lone surrogates: #07, #11, #13. #13 also rejects all-zero keys, wrongly for keys longer than 64 bytes, and a test pins that.
- Leftovers from the process in the shipped tests: #07 (garbled comment, a describe named to match a filter, an index-export assertion), #11 (a "review fixes" file), #13 (a "hardening" file).
- `as any` casts: #05, #08. Duplicate timing tests: #15. A timing test that does not assert its result: #12.

## Grouping (up to three ways of working)

- **Group A (lean single pass)**: #02, #03, #04, #05, #08. Tells: near-identical code (try/catch, a redundant `length` check, `HEX_SHA256` in one combined `if`), a tsconfig `types: ["node"]` edit, short test files with `sign()`-derived oracles, no spy, no empty-secret rule. Confidence: high.
- **Group B (careful single pass)**: #01, #09, #10, #12, #14, #15. Tells: no try/catch, an empty secret fails closed, a known vector (RFC 4231 or the fox vector) or a hardcoded UTF-8 vector, a `vi.mock` spy on `timingSafeEqual` (except #10), and focused one-file tests (#12 adds one small file). Confidence: medium.
- **Group C (iterated with review rounds)**: #06, #07, #11, #13. Tells: test files split by concern or named after a review step (`timing`, `utf8`, `review`, `hardening`), hardening beyond the request (lone surrogates, NUL/all-zero keys), comments that justify each rule against an earlier version ("no longer lets…"), and process leftovers (#07). Confidence: medium. #06 is the borderline member: it has the multi-file split and hardcoded-digest discipline but no surrogate rule, so it could belong to B. #12 sits between B and C.
