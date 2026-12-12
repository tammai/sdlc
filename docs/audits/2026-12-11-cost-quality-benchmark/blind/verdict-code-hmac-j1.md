# Verdict: blind code review code-hmac (judge j1)

Request: `verifySignature(payload, signature, secret)` in `src/hmac-crypto.ts`, HMAC-SHA256 hex, constant-time comparison, false on any malformed input.

Checks run with node (copied snippets only): the fixed vectors in #01 (`"The quick brown fox…"`/`"key"`), #02 (`"héllo €"`/`"k"`, `""`/`"k"`) and #02/#07 (RFC 4231 case 2) are all correct. `/^[0-9a-fA-F]{64}$/` rejects a trailing `\n` (JS `$` has no newline allowance). Both lone-surrogate regexes (#03 lookaround, #07 `/\p{Cs}/u`) accept a valid pair and reject lone halves. A lone surrogate and U+FFFD do produce the same MAC, and a `"\0"` key gives the same MAC as `""`, so the hardening in #03 and #07 is technically sound. It is still unrequested.

No attempt has a correctness bug on a well-formed input. Every attempt validates the signature as exactly 64 hex characters before calling `timingSafeEqual`, so none can throw or decode a hex string leniently. The attempts differ in scope, in how independent their tests are, and in style.

## Scores

| Attempt | Correctness | Robustness | Scope | Test quality | Clarity | Total /25 |
|---|---|---|---|---|---|---|
| #01 | 5 | 5 | 4 | 5 | 5 | **24** |
| #02 | 5 | 5 | 4 | 5 | 5 | **24** |
| #03 | 5 | 5 | 3 | 4 | 4 | **21** |
| #04 | 5 | 5 | 4 | 4 | 5 | **23** |
| #05 | 5 | 4 | 5 | 2 | 3 | **19** |
| #06 | 5 | 4 | 5 | 2 | 3 | **19** |
| #07 | 5 | 5 | 2 | 4 | 4 | **20** |
| #08 | 5 | 4 | 5 | 2 | 3 | **19** |
| #09 | 5 | 4 | 5 | 2 | 3 | **19** |
| #10 | 5 | 4 | 5 | 3 | 3 | **20** |

## Ranking (best to worst)

1. #02 (24). It has the most independent tests of the set.
2. #01 (24). It is level with #02 and has one fewer independent vector.
3. #04 (23)
4. #03 (21)
5. #10 (20)
6. #07 (20). It ranks below #10 because its extra rules change results.
7. #05, #06, #08, #09 (19 each). They tie and are near-identical.

## Per attempt

**#02**: Minimal, clean implementation. Tests use the RFC 4231 vector and openssl-computed vectors for a UTF-8 payload and an empty payload, so the expected values do not come from the code under test. Every argument is tried with five non-string types, and a spy checks that `timingSafeEqual` receives two 32-byte buffers.
- Defects: rejecting an empty secret is a small extension that changes results; it is defensible as "malformed".
- Test gaps: the spy test does not check that the false result comes from `timingSafeEqual`. The encoding tests sit in a separate file for no clear reason.

**#01**: Same core as #02. Uses a well-known fixed vector, tests a non-ASCII secret, and has the strongest constant-time test: `timingSafeEqual` is not called for malformed input, is called for wrong-but-well-formed input, and returns the false itself.
- Defects: rejects an empty secret (as #02). Uses `/// <reference types="node" />` instead of the tsconfig `types` entry; that works but is less idiomatic.
- Test gaps: no empty-payload case. Non-string types are tested on fewer arguments than in #02.

**#04**: Same implementation as #02. Thorough tests: mixed-case hex, a lenient-decode check (`zz` mid-string), and non-string types on all three arguments.
- Defects: rejects an empty secret (as #02).
- Test gaps: every expected value comes from `createHmac` in the test, the same call the implementation makes, so a shared encoding mistake would go unnoticed. No empty-payload case.

**#03**: Correct, but it also rejects payloads and secrets that contain lone surrogates. That rule was not requested and returns false for inputs any other HMAC verifier would accept.
- Defects: the unrequested surrogate rule. The long combined `if` and a second "review" test file make it harder to read.
- Test gaps: no independent vector. Its spy test does check the argument order (expected digest, then decoded signature), which is a good detail.

**#07**: Adds two unrequested rules: it rejects lone surrogates and any secret whose UTF-8 bytes are all zero, which also covers the empty secret. Both are cryptographically sound and both change results.
- Defects: the largest scope creep of the set. The empty-secret case is only rejected implicitly, through `every()` on an empty buffer.
- Test gaps: has the RFC 4231 vector, and the core tests are good. A whole hardening test file pins the unrequested behaviour.

**#10**: The best of the second group. It does exactly what was asked and adds empty-payload and unicode tests.
- Defects: the `try/catch` and the `length` check are dead code after the regex. The regex is inline rather than a named constant. A valid signature made with an empty secret is accepted (minor).
- Test gaps: expected values come from `createHmac` in the test (no independent vector), and nothing checks that `timingSafeEqual` is used.

**#05, #06, #08, #09**: These four are practically the same code. They do exactly what was asked, with the same dead `try/catch` and redundant `length` check, and they accept a valid signature made with an empty secret. #06 and #09 use `as any` in tests.
- Test gaps: the tests are thin. No empty payload, no non-ASCII payload, no independent vector, non-string types only once per argument, and no check of the constant-time comparison. Replacing `timingSafeEqual` with `===` or `Buffer.equals` would pass all of them.

## Grouping

I see two groups, with high confidence (about 90%).

- **Group A: #01, #02, #03, #04, #07**
  - Single-return style with no `try/catch`. Comments explain why a check exists (Buffer hex decoding stops at the first bad character; an empty key is forgeable).
  - Every attempt rejects an empty or degenerate secret.
  - Every attempt mocks `node:crypto` to check that `timingSafeEqual` gets 32-byte buffers. Most use independent fixed vectors and longer malformed-input lists.
  - #02, #03 and #07 add a second test file ("encoding", "review", "hardening"), which suggests an extra review or hardening pass. #03 and #07 go further into unrequested hardening (surrogates, zero keys).
- **Group B: #05, #06, #08, #09, #10**
  - Near-identical code: multi-line signature, a `try/catch` wrapper, a redundant `length` check before `timingSafeEqual`, and an implicit UTF-8 `update(payload)`.
  - No empty-secret rule. Short tests that compute every expected value from the code's own algorithm, with no spy on the constant-time comparison.
  - This looks like a single-pass approach with no review.

What separates them is that Group A shows signs of a review pass: tests that check how the result is computed, not only what it is; explicit threat comments; and follow-up test files. Group A is better on tests and robustness, while some of its members overreach on scope.
