# Blind verdict: risk (judge j2)

Request: add `verifySignature(payload, signature, secret)` to `src/hmac-crypto.ts`. It checks an HMAC-SHA256 hex signature with a constant-time comparison and returns false on any malformed input. Risk: high.

## My own read of the final code (before reading the reports)

### Attempt A
- The implementation is correct. It checks `typeof` first, rejects an empty secret, uses an anchored 64-hex regex (JS `$` does not match before a trailing `\n`), and calls `timingSafeEqual` on two 32-byte buffers inside a `try/catch`.
- **Unrequested behaviour:** a payload or secret that contains a lone UTF-16 surrogate returns `false` (`/\p{Surrogate}/u`). This fails closed, so it is safe, but the request does not ask for it. It also rejects a signature that a Node signer would produce for such a string.
- **Test gap:** no test checks that an empty payload with its correct signature is accepted.
- **Test gap:** every expected value comes from the same `createHmac(...).update(p, "utf8")` call the code makes. There is no independent known-answer vector such as RFC 4231. The multi-byte test does pin UTF-8 against latin1, but a shared mistake in the helper and the code would not be caught.
- **Test gap:** the `timingSafeEqual` spy runs only on the matching path.
- **Test hygiene:** `vi.doMock` is undone only at the end of the test body, with no `try/finally` or `afterEach`.
- **Unverified:** `\p{...}` with the `u` flag needs an ES2018+ target and lib. Nothing confirms the project's target.
- `index.ts` re-exports the function and `tsconfig` gains `types: ["node"]`. Both are minor.

### Attempt B
- The implementation is correct and minimal. It does the same type, empty-secret and regex guards, then calls `timingSafeEqual` (no `try/catch` is needed, because nothing after the guards can throw). The comment explains why the regex must run before `Buffer.from(hex)`.
- The tests include the RFC 4231 known-answer vector, a hard-coded digest for a non-ASCII payload, and an empty payload. The spy test uses a non-matching signature and asserts that both buffers are 32 bytes.
- **Remaining issue:** a lone surrogate collides with U+FFFD. The impact is low and it is not a spec violation.
- **Test gap:** the spy test does not tie the return value to the `timingSafeEqual` result.
- **Test gap:** `Symbol` is not in the non-string list. This is trivial.
- No `index.ts` re-export. The reviews say the spec decided this.

## Score table (1–5)

| Attempt | Accuracy | Severity calibration | Coverage | Evidence & actionability | Follow-through | Effect on code | Total /30 |
|---|---|---|---|---|---|---|---|
| A | 3 | 2 | 3 | 3 | 2 | 2 | **15** |
| B | 5 | 4 | 4 | 5 | 5 | 5 | **28** |

## Ranking (best to worst review)

1. **B** (28)
2. **A** (15)

## Why

**A.** The round-1 code review raised the lone-surrogate collision as a *medium bug* and failed the change on it alone. The request does not cover this, and A's own security review rates the same issue "low, not a bug against the spec". That call pushed unrequested behaviour, plus README and CHANGELOG text, into the code. Round 2 does not show that it checked the C1 fix. It does not follow up C2 (the `doMock` cleanup is still unfixed) and it adds only low-value tickets. The security review is the strongest part of A's process: it covers hex truncation, `$` and `\n`, hostile types and fail-closed behaviour, and it finds the spy-only-on-match gap. It came too late to correct the code review's call, though. None of A's reviews noticed the untested empty payload or the missing independent test vector.

**B.** Round 1 found the most important real gap in a crypto change. Every test payload was ASCII, and the `sign()` helper shares the code's encoding call, so a switch to `latin1` would pass. The empty-payload decision was also untested. The review gave a precise fix: a hard-coded external digest and an empty-payload case. It correctly rated the surrogate collision low and left it for the spec decision. Round 2 checks the fix properly. It explains byte by byte why `latin1` would now fail, and it checks mock isolation per file, the build exclusion, the test lock and the class of other unpinned decisions. The security review's S-02 is sharper than A's equivalent: it says the result is not tied to the `timingSafeEqual` return value. The only deduction is that "medium bug / FAIL" is slightly heavy for a pure test gap, but on a high-risk change it is defensible.

## Defects in the final code that no review caught

- **A:** no test accepts an empty payload with its correct signature.
- **A:** no independent known-answer vector. Every expected digest comes from the same `createHmac` path the code uses.
- **A:** the `/\p{Surrogate}/u` guard depends on an ES2018+ target and lib, and nothing confirms the project's target.
- **A (found but not fixed):** C2 (the `doMock` leak if the test fails) is still in the final code. Round 2 does not mention it.
- **A (found but not fixed):** S2 (the spy runs only on the matching path) is still in the final code.
- **B:** `Symbol` is not among the non-string arguments tested, although the security review says that case is handled. This is trivial.
- **B:** S-02 is ticketed, not fixed. B has no other uncaught defects worth naming.

## Which reviews I would trust on a real project

I would trust B's reviews. Each finding comes with a probe that settles it, a concrete fix, and a statement of what the fix must keep working. Severity follows the request as written: out-of-scope hardening goes to a ticket and a spec decision, not to a FAIL. The closing round checks the fix instead of assuming it worked. Most importantly, it caught the subtle, high-value issue in crypto test suites: tests that verify the code against itself. A's security review alone is close to B's standard. A's code-review rounds are terse and miscalibrated, and their follow-through is thin. They turned a spec-neutral edge case into a blocking bug, which drove unrequested scope, and they missed the real test gaps. I would not rely on A's code review without a second reviewer.
