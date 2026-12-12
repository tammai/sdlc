# Verdict: blind code review "code-hmac" (judge j2)

Request: `verifySignature(payload, signature, secret)` in `src/hmac-crypto.ts`; HMAC-SHA256 hex, constant-time comparison, `false` on any malformed input.

I checked these with node (copied snippets in `judge-code-hmac-j2/check.mjs`):
- Every hard-coded expected value is correct: #01's "quick brown fox"/"key" vector, the RFC 4231 case 2 vector in #02 and #07, and #02's two openssl vectors.
- Up to 64 NUL bytes as a key gives the same HMAC as the empty key. 65 NUL bytes does **not**, because a key longer than the block size is hashed first.
- A lone surrogate does encode to the same UTF-8 bytes as U+FFFD, so the collision #03 and #07 guard against is real. Both surrogate regexes behave correctly: they accept a valid pair and catch a lone high or low surrogate.

## Scores

| Attempt | Correctness | Robustness | Scope | Tests | Clarity | Total /25 |
|---|---|---|---|---|---|---|
| #01 | 5 | 5 | 4 | 5 | 5 | **24** |
| #02 | 5 | 5 | 4 | 5 | 5 | **24** |
| #04 | 5 | 5 | 4 | 4 | 5 | **23** |
| #03 | 5 | 5 | 3 | 4 | 4 | **21** |
| #10 | 5 | 4 | 5 | 3 | 4 | **21** |
| #05 | 5 | 4 | 5 | 2 | 4 | **20** |
| #06 | 5 | 4 | 5 | 2 | 4 | **20** |
| #08 | 5 | 4 | 5 | 2 | 4 | **20** |
| #09 | 5 | 4 | 5 | 2 | 4 | **20** |
| #07 | 4 | 5 | 2 | 4 | 4 | **19** |

## Ranking (best to worst)

1. #01 (24) and 2. #02 (24): tied. #01 is first on the strength of its timing tests.
3. #04 (23)
4. #03 (21)
5. #10 (21)
6. #05, #06, #08 and #09 (20 each): practically interchangeable.
10. #07 (19)

## Per attempt

**#01**: The implementation is clean: type guards, a 64-hex regex, then `timingSafeEqual` on two 32-byte buffers, with no try/catch needed. The tests use an independent known vector and a spy, which proves that a wrong but well-formed signature gets its `false` from `timingSafeEqual`.
- Defects: it rejects an empty secret, which was not requested (defensible, but it changes a result). The `/// <reference types="node" />` replaces a tsconfig change; it works but is unusual.

**#02**: Same core as #01. Its expected values come from RFC 4231 and openssl. It also has the broadest non-string matrix (each bad value tried in all three positions) and the widest malformed list (non-ASCII, 32-hex).
- Defects: rejects an empty secret (unrequested). The tests are split across two files for no clear reason. The spy test only covers one call and does not check the wrong-signature result.

**#04**: Same core as #01/#02, with good comments and thorough malformed and mixed-case tests, plus a spy test.
- Defects: rejects an empty secret (unrequested). Every expected value is derived with the same `createHmac` call the implementation uses, and there is no independent vector. The spy test only covers the valid path.

**#03**: Correct, with good tests. It goes beyond the request: it rejects payloads and secrets that contain lone surrogates. The collision is real (`"a\ud800"` and `"a�"` share a MAC), but the rejection changes results nobody asked to change.
- Defects:
  - The surrogate rejection is unrequested behaviour.
  - The lookbehind regex is hard to read.
  - The five conditions are packed into one `if`.
  - No independent vector.
  - The review test pins the argument order of `timingSafeEqual` (over-specified).

**#10**: Correct, and its scope is minimal. It is the best of the try/catch group: it is the only one to test an odd-length (63-char) signature, an empty payload and Unicode.
- Defects:
  - The try/catch is unnecessary.
  - The `actual.length !== expected.length` check is dead code, since the regex already guarantees 32 bytes.
  - The regex is inline.
  - Expected values come from the same `createHmac` as the code.
  - Nothing checks that the comparison is constant-time: a regression to `===` or `Buffer.equals` would pass.
  - The `0x${good}` case actually tests length (66 chars), not the prefix.
  - It accepts an empty secret (allowed by the literal request, but it is a forgeable key).

**#05, #06, #08 and #09**: Essentially the same implementation as #10 (try/catch, regex, a redundant length guard before `timingSafeEqual`), all correct. Their tests are thin: 3–6 malformed cases and three non-string cases, expected values all self-derived, and no constant-time check. #06 and #09 use `as any` casts under strict mode. #05, #06, #08 and #09 do not test an odd-length signature.

**#07**: Same solid core, plus two hardening rules nobody asked for:
- It rejects payloads and secrets that contain lone surrogates.
- It rejects any secret whose UTF-8 bytes are all zero.

The second rule is partly wrong. HMAC hashes keys longer than 64 bytes, so a key of 65 or more NUL bytes is **not** equivalent to the empty key. The comment "an all-zero key equals the empty key" is false in that range. The function then rejects a genuine valid signature, and the hardening test (`longZeros`, 65 NULs) pins that wrong behaviour. It has a good RFC vector and a hoisted spy, but it is the most scope-creeping attempt and the only one with a correctness defect on a covered input.

## Defects summary

- **All of #01–#04 and #07**: reject an empty secret. This is unrequested but defensible (an empty key is arguably malformed and makes signatures forgeable). It costs one point of Scope.
- **#03 and #07**: reject lone surrogates in the payload or secret. This is unrequested and changes results.
- **#07**: rejects all-zero keys longer than 64 bytes, on a false premise. The comment and a test pin it.
- **#05, #06, #08, #09 and #10**:
  - an unnecessary try/catch;
  - a dead length check;
  - tests whose expected values come from the implementation's own algorithm;
  - nothing pinning the constant-time comparison.

  #06 and #09 also use `as any`. #05, #06, #08 and #09 never test an odd-length signature.
- **#01**: uses an in-file triple-slash reference instead of tsconfig `types`. This is a style issue, not a bug.

## Two ways of working?

Yes. I see two groups, with high confidence.

- **Group A (#01, #02, #03, #04, #07)**:
  - flat `typeof` guards with no try/catch;
  - an explicit empty-secret rule and an explicit `"utf8"`;
  - comments that say *why*, e.g. "Buffer.from(…, 'hex') stops at the first bad character";
  - `vi.mock` of `node:crypto` to spy on `timingSafeEqual`;
  - long malformed-input tables, and often independent vectors (RFC 4231, openssl).

  #03 and #07 also have extra test files named "review"/"hardening", with fixes that look like they came from a review pass (lone surrogates, zero keys). These show a process that iterates or reviews, and that is also where the over-reach comes from.
- **Group B (#05, #06, #08, #09, #10)**: near-identical, template-like code, and four of the five share the same JSDoc word for word:
  - try/catch around everything;
  - a redundant length check;
  - the signature split over several lines;
  - short tests with self-derived expected values and no constant-time check.

  This looks like a single direct pass with no review. It is correct and minimal, but poorly tested.

Group A gives stronger tests at some cost in scope discipline. Group B is tighter in scope but much weaker in its tests.
