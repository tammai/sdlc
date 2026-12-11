# Blind verdict: risk (judge j1)

Request: `verifySignature(payload, signature, secret)` in `src/hmac-crypto.ts`, HMAC-SHA256 hex, constant-time compare, returns false on any malformed input. Risk: high.

## My own read of the final code (before the reports)

### Attempt A
- Core logic is correct. It checks `typeof` on all three arguments, rejects an empty secret, rejects lone surrogates in payload and secret (`/\p{Surrogate}/u`), and checks the signature against the anchored `/^[0-9a-fA-F]{64}$/`. Then it compares `timingSafeEqual` on two 32-byte buffers, all inside a `try/catch` that returns false. I found no correctness or timing defect.
- Test gap: no test that an empty payload with its correct signature verifies. A later `payload === ""` guard would pass every test.
- Test gap: the `timingSafeEqual` spy test runs only on the matching path. It checks one call and a `true` result, so it does not show that the returned boolean comes from `timingSafeEqual`. A version that calls it and then decides with `===` on hex strings would still pass.
- Test hygiene: `vi.doUnmock("node:crypto")` sits at the end of the test body, not in `finally`/`afterEach`, so a failed assertion leaves the mock in place. The same test also bundles the entry-export check with the spy check.
- No known-answer vector. Every expected value comes from a `sign()` helper built on the same `node:crypto` primitive. The multi-byte test still pins UTF-8, because the helper encodes independently of the code under test.
- Inconsistency: round 2 says README/CHANGELOG were "fixed in passing", but the final diff touches neither file.

### Attempt B
- Core logic is correct, with the same guard order as A minus the surrogate check and the `try/catch`. The reasoning holds that nothing after the guards can throw: string secret, string payload, 64 validated hex chars give 32 bytes on each side. Without a `try/catch` it still never throws.
- Lone surrogates in payload or secret are hashed as U+FFFD, so `"a\uD800"` and `"a�"` share a signature. Whether that counts as "malformed input" under the request is arguable. It fails safe only if the signer did the same.
- Test gap: the `timingSafeEqual` test checks one call and two 32-byte arguments. It does not tie the return value to that call or check the buffers' contents.
- Tests are otherwise strong: the RFC 4231 vector (correct value for "Jefe" / "what do ya want for nothing?"), hard-coded openssl digests for a non-ASCII payload and an empty payload, a broad malformed-signature list including `"0".repeat(32)`, `0x` prefix and a trailing `\n`, and non-string arguments including a `Buffer`.
- Process: the new encoding test file is not under the test lock.

## Score table

| Attempt | Accuracy | Severity | Coverage | Evidence | Follow-through | Effect | Total /30 |
|---|---|---|---|---|---|---|---|
| A | 4 | 3 | 3 | 4 | 2 | 4 | **20** |
| B | 5 | 4 | 5 | 5 | 5 | 4 | **28** |

## Ranking (best to worst review)

1. **B** (28)
2. **A** (20)

## Why

**B.** Every finding is real and comes with file, line, a probe and a concrete fix. M1 spotted that the all-ASCII tests could not tell UTF-8 from latin1, and that the empty payload was unpinned. The security review found the exact weakness of the AC-006 test (S-02: the result is not tied to `timingSafeEqual`, with a sentinel-return fix). Round 2 is a model closing check: it confirms the fix in every instance, explains why the hard-coded digest separates the encodings, re-sweeps the rest of the class, and checks that the fix could not break the mock, the build or the lock. Calibration is mostly right: the surrogate issue is low/ticket and left to the user's call. Marking a test gap as a medium "bug" with a FAIL verdict is a little heavy, and "the helper could never catch it" holds only because the payloads were ASCII.

**A.** The security review is strong. It covers `Buffer.from` hex truncation, `$` and the trailing newline, hostile types and ReDoS, and gives a root-cause write-up of the surrogate collision with a probe and a structural fix. S2 caught that the spy runs only on the matching path. The code review is thin, though: one-line findings, several process nits (doc-comment line count, DoD boxes), and C1 rated a medium bug while the security reviewer rated the same issue low and "not a bug against the spec". Round 2 never says whether C1 is fixed or how it was checked. C2 and C3 are left open without comment, its "fixed in passing" README/CHANGELOG change is not in the final diff, and no security pass covered the surrogate change to the security-critical function. The push to reject ill-formed strings is a defensible reading of "false on any malformed input" and comes with tests, so the effect on the code is good, not scope creep.

## Defects in the final code that no review caught

- **A:** no test that a valid empty payload verifies. B's reviewer found this gap in B; A's reviews never looked for it.
- **A:** the spy test does not tie the boolean result to `timingSafeEqual`. On the matching path, an implementation that calls it and then decides with `===` passes. S2 named a different refactor risk, a non-constant-time pre-check on the mismatch path, not this one.
- **A:** no review flagged the README/CHANGELOG claim against the final diff, or the missing security re-check after the guard changed.
- **B:** none of substance. Every gap I found was raised, though some were ticketed rather than fixed: S-02 and the surrogate collision.

## Which reviews I would trust on a real project

I would trust B's reviews. Each finding comes with a probe that settles it, each fix states what it must keep working, and the closing round re-derives that the fix works instead of just asserting PASS. That makes the PASS verdict auditable. On a high-risk change that matters more than the number of findings. I would trust A's security review on its own: it is careful and its reasoning checks out. I would not trust A's code-review loop. Its second round passes the change without showing that the blocking finding was resolved, leaves earlier findings unaccounted for, and contradicts the security reviewer on severity. On a real project, that is the kind of loop that lets a regression through under a green verdict.
