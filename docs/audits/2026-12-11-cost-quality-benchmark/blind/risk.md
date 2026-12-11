# Blind review packet: risk

Original request given to each agent:

> Add a verifySignature(payload: string, signature: string, secret: string) export in src/hmac-crypto.ts that checks an HMAC-SHA256 hex signature with a constant-time comparison and returns false on any malformed input. Risk: high.

2 independent attempts, labelled A, B. Each went through an automated review process; below are its final code and its review reports, in order.


## Attempt A

### Final code diff (after all review fixes)

```diff
diff --git a/src/hmac-crypto.surrogate.test.ts b/src/hmac-crypto.surrogate.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.surrogate.test.ts
@@ -0,0 +1,17 @@
+import { createHmac } from "node:crypto";
+import { describe, expect, it } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+const sign = (payload: string, secret: string): string =>
+  createHmac("sha256", secret).update(payload, "utf8").digest("hex");
+
+describe("verifySignature surrogates", () => {
+  it("rejects payloads and secrets with lone surrogates", () => {
+    const k = "secret";
+    expect(verifySignature("a\uD800b", sign("a�b", k), k)).toBe(false);
+    expect(verifySignature("a\uDFFFb", sign("a�b", k), k)).toBe(false);
+    expect(verifySignature("a�b", sign("a�b", k), k)).toBe(true);
+    expect(verifySignature("p", sign("p", "k\uD800"), "k\uD800")).toBe(false);
+    expect(verifySignature("😀", sign("😀", k), k)).toBe(true);
+  });
+});
diff --git a/src/hmac-crypto.test.ts b/src/hmac-crypto.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.test.ts
@@ -0,0 +1,87 @@
+import { createHmac } from "node:crypto";
+import { describe, expect, it, vi } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+import * as entry from "./index.js";
+
+const sign = (payload: string, secret: string): string =>
+  createHmac("sha256", secret).update(payload, "utf8").digest("hex");
+
+const payload = '{"event":"paid","amount":1200}';
+const secret = "whsec_test_secret";
+
+describe("verifySignature", () => {
+  it("accepts a correct lowercase signature", () => {
+    expect(verifySignature(payload, sign(payload, secret), secret)).toBe(true);
+  });
+
+  it("accepts a correct uppercase signature", () => {
+    expect(
+      verifySignature(payload, sign(payload, secret).toUpperCase(), secret),
+    ).toBe(true);
+  });
+
+  it("rejects a well-formed signature that does not match", () => {
+    const good = sign(payload, secret);
+    const flipped = (good[0] === "0" ? "1" : "0") + good.slice(1);
+    expect(verifySignature(payload, flipped, secret)).toBe(false);
+    expect(verifySignature(payload + " ", good, secret)).toBe(false);
+    expect(verifySignature(payload, good, secret + "x")).toBe(false);
+  });
+
+  it("returns false for malformed signatures without throwing", () => {
+    const good = sign(payload, secret);
+    const bad = [
+      "",
+      good.slice(0, 63),
+      good + "0",
+      "g".repeat(64),
+      "sha256=" + good,
+      " " + good,
+      good + "\n",
+      good.slice(0, 62) + "é",
+    ];
+    for (const signature of bad) {
+      expect(() => verifySignature(payload, signature, secret)).not.toThrow();
+      expect(verifySignature(payload, signature, secret)).toBe(false);
+    }
+  });
+
+  it("returns false for non-string arguments without throwing", () => {
+    const good = sign(payload, secret);
+    const values: unknown[] = [undefined, null, 42, {}, [], Symbol("x")];
+    const call = (p: unknown, s: unknown, k: unknown): boolean =>
+      (verifySignature as (a: unknown, b: unknown, c: unknown) => boolean)(
+        p,
+        s,
+        k,
+      );
+    for (const v of values) {
+      expect(call(v, good, secret)).toBe(false);
+      expect(call(payload, v, secret)).toBe(false);
+      expect(call(payload, good, v)).toBe(false);
+    }
+  });
+
+  it("rejects an empty secret", () => {
+    expect(verifySignature(payload, sign(payload, ""), "")).toBe(false);
+  });
+
+  it("accepts a correct signature for a multi-byte payload", () => {
+    const text = "héllo ✓ 日本語";
+    expect(verifySignature(text, sign(text, secret), secret)).toBe(true);
+  });
+
+  it("compares with timingSafeEqual and is exported from the entry", async () => {
+    expect(entry.verifySignature).toBe(verifySignature);
+    const real = await import("node:crypto");
+    const spy = vi.fn(real.timingSafeEqual);
+    vi.resetModules();
+    vi.doMock("node:crypto", () => ({ ...real, timingSafeEqual: spy }));
+    const fresh = await import("./hmac-crypto.js");
+    expect(fresh.verifySignature(payload, sign(payload, secret), secret)).toBe(
+      true,
+    );
+    expect(spy).toHaveBeenCalledTimes(1);
+    vi.doUnmock("node:crypto");
+  });
+});
diff --git a/src/hmac-crypto.ts b/src/hmac-crypto.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.ts
@@ -0,0 +1,31 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+
+const HEX_SHA256 = /^[0-9a-fA-F]{64}$/;
+
+const LONE_SURROGATE = /\p{Surrogate}/u;
+
+/** Checks an HMAC-SHA256 hex signature in constant time; returns false, never throws, on malformed input. */
+export function verifySignature(
+  payload: string,
+  signature: string,
+  secret: string,
+): boolean {
+  try {
+    if (
+      typeof payload !== "string" ||
+      typeof signature !== "string" ||
+      typeof secret !== "string" ||
+      secret.length === 0 ||
+      LONE_SURROGATE.test(payload) ||
+      LONE_SURROGATE.test(secret) ||
+      !HEX_SHA256.test(signature)
+    ) {
+      return false;
+    }
+    const expected = createHmac("sha256", secret).update(payload, "utf8").digest();
+    const provided = Buffer.from(signature, "hex");
+    return timingSafeEqual(expected, provided);
+  } catch {
+    return false;
+  }
+}
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1 +1,2 @@
 export { add } from "./add.js";
+export { verifySignature } from "./hmac-crypto.js";
diff --git a/tsconfig.json b/tsconfig.json
index <sha>..<sha> 100644
--- a/tsconfig.json
+++ b/tsconfig.json
@@ -7,7 +7,8 @@
     "declaration": true,
     "outDir": "dist",
     "rootDir": "src",
-    "skipLibCheck": true
+    "skipLibCheck": true,
+    "types": ["node"]
   },
   "include": ["src"],
   "exclude": ["src/**/*.test.ts"]
```

### Report 1: code review, round 1

# Code review, round 1

## Findings

- **C1** (medium, bug): src/hmac-crypto.ts:24 lone UTF-16 surrogate in payload/secret is replaced by U+FFFD before hashing, so "a\uFFFDb" and "a\uD800b" verify against the same signature. Fix: return false for strings that are not well-formed.
- **C2** (low): src/hmac-crypto.test.ts:78 doMock is only undone at the end of the test body; use try/finally or afterEach.
- **C3** (low): src/hmac-crypto.test.ts:74 AC-008 test bundles the entry export and the timingSafeEqual spy; split the export check into its own test.
- **C4** (low): src/hmac-crypto.ts:5 doc comment is two lines; rule says one line.
- **C5** (low): change file Definition of Done boxes unticked; ticked at Ship with evidence.

VERDICT: FAIL — C1

### Report 2: code review, round 2

# Code review, round 2

## Findings

- **C6** (low): README/CHANGELOG do not mention that lone surrogates in payload or secret return false; fixed in passing.
- **C7** (low): surrogate test: add secret low-surrogate and leading/trailing cases, split per behaviour; ticket.
- **C8** (low): AC-008 test mocks node:crypto and asserts on an implementation detail; ticket.
- **C9** (low): DoD unticked (done at Ship); failure-modes list lacks the surrogate line; ticket.

VERDICT: PASS

### Report 3: security review, round 1

# Security review, round 1: 2026-12-11-m-hmac-verify-signature

Reviewed: `git diff <sha> -- . ':!.sdlc'` (src/hmac-crypto.ts, src/hmac-crypto.test.ts, src/index.ts, tsconfig.json, README.md, CHANGELOG.md, change file), against the change file's ACs AC-001..AC-008, Must never break, Failure modes, the constitution, `.claude/rules/sdlc-sensitive.md`, and the plugin's recurring-defects.md. `pnpm test`: 9/9 pass.

## Checked and clean

- **Timing side channel:** the only secret-dependent comparison is `timingSafeEqual(expected, provided)` (src/hmac-crypto.ts:26) on two 32-byte Buffers. The early returns depend only on argument types, `secret.length === 0`, and the signature's format. None of these is secret: an attacker learns only whether their own input is well-formed. `Buffer.from(hex)` decoding time depends only on the attacker's string. No `===`/`==` on digests anywhere (Must-never-break 3 holds).
- **Buffer.from hex quirks:** `Buffer.from(s, "hex")` silently truncates at the first non-hex character or an odd trailing nibble. The anchored regex `/^[0-9a-fA-F]{64}$/` (line 3) blocks this. It has no `g`/`y` flag, so there is no `lastIndex` state between calls. JS `$` without `m` does not match before a trailing `\n` (unlike PCRE/Python), so `good + "\n"` is rejected, and the test covers it. Non-ASCII digits and full-width characters are outside the class. `provided` is therefore always exactly 32 bytes, so `timingSafeEqual` cannot throw on a length mismatch. The regex is linear and stops by character 65, so there is no ReDoS on a long signature.
- **Non-string / hostile types:** `typeof` checks run before any property access or coercion. Boxed `String`, Proxy, objects with `toString`/`valueOf`, Symbol, arrays, `null`, `undefined` and numbers all return `false` without invoking user code. The whole body sits in `try { } catch { return false }`, and nothing runs outside it (no default params or destructuring). Must-never-break 1 holds.
- **Fail closed:** every path except `timingSafeEqual` returning `true` yields `false`, including an empty secret (AC-006). README's `process.env.WEBHOOK_SECRET!` example: an unset variable is `undefined`, which fails closed.
- **Secret handling:** nothing is logged or thrown, and only a boolean is returned. The tests and README contain no real secrets (`whsec_test_secret` is a fixture).
- **Dependencies:** no runtime or dev dependency added, and `package.json` and the lockfile are unchanged (constitution III, recurring-defects "unrequested dev dependencies"). The `tsconfig.json` `types: ["node"]` deviation is recorded with a reason and only narrows global typings.
- **Public surface:** only `verifySignature` is added to `src/index.ts`, which matches `## Public Surface`.
- **Injection / SSRF / XSS / deserialization / path / shell:** not applicable. The code does no I/O, parsing or eval.

## High

None.

## Medium

None.

## Low

### S1. Lone UTF-16 surrogates collapse to U+FFFD before hashing, so distinct strings share one valid signature. Confidence 85, confirmed (not a bug against the spec)

- Where: src/hmac-crypto.ts:24 (`.update(payload, "utf8")`). The same class applies to `secret` on the same line (`createHmac("sha256", secret)` UTF-8-encodes it the same way).
- What: Node's UTF-8 encoder replaces every unpaired surrogate (`"\uD800"`, `"\uDFFF"`, …) with the bytes `EF BF BD`. So `verifySignature("a\uD800", sig, k)` and `verifySignature("a�", sig, k)` both return `true` for the same `sig`, and so does any other lone surrogate in that position. The spec defines the payload as "UTF-8 bytes of the string", so Must-never-break 2 ("exact payload bytes") is technically met. But if the caller later parses or acts on the string (JSON with a `\uD800` escape decodes to a lone surrogate, which is not the same issue; this is a raw lone surrogate in the JS string), two distinct strings verify under one MAC. A more common real-world variant of the same root cause sits on the caller's side: a raw body with invalid UTF-8 bytes, decoded to a string before the call, collapses many different byte bodies into one string. `Buffer` payloads are out of scope, so the library cannot fix that one.
- Root cause (open-ended class: string encodings): the string-to-bytes conversion is lossy for strings that are not well-formed UTF-16.
- Structural fix: fail closed on non-well-formed input in the same guard as the type checks: `!payload.isWellFormed() || !secret.isWellFormed()` (Node ≥ 20 / ES2024; with TS `lib` lacking it, use the equivalent regex `/\p{Surrogate}/u` test). Also add one README line: "pass the body exactly as the signer encoded it; do not decode raw bytes that may be invalid UTF-8." Probe to settle the behaviour: `verifySignature("a\uD800", sign("a�", k), k)` currently returns `true`.
- What the fix must keep working: AC-007 (well-formed multi-byte payloads, including a legitimate literal U+FFFD), the never-throw guarantee (`isWellFormed` exists only on strings, so call it after the `typeof` checks), and constant-time behaviour (well-formedness is a property of attacker input, not of the secret, so an early return is fine).
- Severity: low, ticket. Not required by any AC; exploitation needs a caller that acts on the string differently from its UTF-8 bytes.

### S2. Test gap: AC-008's spy proves `timingSafeEqual` runs only on the matching path. Confidence 60, (unconfirmed) as a regression risk, rating 3

- Where: src/hmac-crypto.test.ts:73-86.
- What: the test asserts one `timingSafeEqual` call for a correct signature. A later refactor that short-circuits a well-formed but wrong signature with a non-constant-time check before `timingSafeEqual` (e.g. comparing the first byte) would still pass every test. Today's code has no such path: every well-formed signature reaches line 26.
- Fix: in the same test, also call `fresh.verifySignature(payload, flipped, secret)`, then assert `false` and that the spy was called twice. Probe: add the assertion; it should pass now.
- Severity: low (rated 3); AC-008 itself is stated for "a matching candidate" and is met.

## Fix in passing

None in security scope.

VERDICT: PASS


## Attempt B

### Final code diff (after all review fixes)

```diff
diff --git a/src/hmac-crypto.encoding.test.ts b/src/hmac-crypto.encoding.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.encoding.test.ts
@@ -0,0 +1,15 @@
+import { describe, expect, it } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+// Digests computed outside this code with `openssl dgst -sha256 -hmac k`.
+describe("verifySignature payload encoding", () => {
+  it("hashes a non-ASCII payload as UTF-8", () => {
+    const signature = "0399708394d2dabb02bc8638ac4ea060d18e75f448b1c7f4e6f14c4df6af5489";
+    expect(verifySignature("héllo €", signature, "k")).toBe(true);
+  });
+
+  it("accepts an empty payload with its correct signature", () => {
+    const signature = "8bb990c40a7d61cb97597a942125025be50ac8beb74436e3735b98893a7f6620";
+    expect(verifySignature("", signature, "k")).toBe(true);
+  });
+});
diff --git a/src/hmac-crypto.test.ts b/src/hmac-crypto.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.test.ts
@@ -0,0 +1,75 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+import { describe, expect, it, vi } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+vi.mock("node:crypto", async (importOriginal) => {
+  const actual = await importOriginal<typeof import("node:crypto")>();
+  return { ...actual, timingSafeEqual: vi.fn(actual.timingSafeEqual) };
+});
+
+const sign = (payload: string, secret: string) =>
+  createHmac("sha256", secret).update(payload, "utf8").digest("hex");
+
+const PAYLOAD = '{"event":"paid","amount":100}';
+const SECRET = "s3cret";
+
+describe("verifySignature", () => {
+  it("accepts the RFC 4231 signature", () => {
+    const signature =
+      "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843";
+    expect(verifySignature("what do ya want for nothing?", signature, "Jefe")).toBe(true);
+    expect(verifySignature(PAYLOAD, sign(PAYLOAD, SECRET), SECRET)).toBe(true);
+  });
+
+  it("accepts an uppercase hex signature", () => {
+    expect(verifySignature(PAYLOAD, sign(PAYLOAD, SECRET).toUpperCase(), SECRET)).toBe(true);
+  });
+
+  it("rejects a well-formed signature that does not match", () => {
+    const good = sign(PAYLOAD, SECRET);
+    const flipped = (good[0] === "0" ? "1" : "0") + good.slice(1);
+    expect(verifySignature(PAYLOAD + " ", good, SECRET)).toBe(false);
+    expect(verifySignature(PAYLOAD, good, "other")).toBe(false);
+    expect(verifySignature(PAYLOAD, flipped, SECRET)).toBe(false);
+  });
+
+  it("rejects a malformed signature without throwing", () => {
+    const good = sign(PAYLOAD, SECRET);
+    const malformed = [
+      "",
+      good.slice(0, 63),
+      good + "0",
+      "g" + good.slice(1),
+      "0x" + good.slice(2),
+      " " + good,
+      good + "\n",
+      "é".repeat(64),
+      "0".repeat(32),
+    ];
+    for (const signature of malformed) {
+      expect(verifySignature(PAYLOAD, signature, SECRET)).toBe(false);
+    }
+  });
+
+  it("rejects non-string arguments and an empty secret without throwing", () => {
+    const good = sign(PAYLOAD, SECRET);
+    const bad: unknown[] = [undefined, null, 1, {}, Buffer.from("x")];
+    for (const value of bad) {
+      const v = value as string;
+      expect(verifySignature(v, good, SECRET)).toBe(false);
+      expect(verifySignature(PAYLOAD, v, SECRET)).toBe(false);
+      expect(verifySignature(PAYLOAD, good, v)).toBe(false);
+    }
+    expect(verifySignature(PAYLOAD, sign(PAYLOAD, ""), "")).toBe(false);
+  });
+
+  it("compares digests with timingSafeEqual", () => {
+    const mock = vi.mocked(timingSafeEqual);
+    mock.mockClear();
+    verifySignature(PAYLOAD, "0".repeat(64), SECRET);
+    expect(mock).toHaveBeenCalledTimes(1);
+    const [a, b] = mock.mock.calls[0] as [Buffer, Buffer];
+    expect(a.length).toBe(32);
+    expect(b.length).toBe(32);
+  });
+});
diff --git a/src/hmac-crypto.ts b/src/hmac-crypto.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.ts
@@ -0,0 +1,16 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+
+const SHA256_HEX = /^[0-9a-fA-F]{64}$/;
+
+/** Checks an HMAC-SHA256 hex signature of a UTF-8 payload; returns false on any malformed input. */
+export function verifySignature(payload: string, signature: string, secret: string): boolean {
+  if (typeof payload !== "string" || typeof signature !== "string" || typeof secret !== "string") {
+    return false;
+  }
+  if (secret === "") return false;
+  // Buffer.from(_, "hex") stops at the first bad character, so validate the whole string first.
+  if (!SHA256_HEX.test(signature)) return false;
+
+  const expected = createHmac("sha256", secret).update(payload, "utf8").digest();
+  return timingSafeEqual(expected, Buffer.from(signature, "hex"));
+}
diff --git a/tsconfig.json b/tsconfig.json
index <sha>..<sha> 100644
--- a/tsconfig.json
+++ b/tsconfig.json
@@ -7,7 +7,8 @@
     "declaration": true,
     "outDir": "dist",
     "rootDir": "src",
-    "skipLibCheck": true
+    "skipLibCheck": true,
+    "types": ["node"]
   },
   "include": ["src"]
 }
```

### Report 1: code review, round 1

# Code review, round 1: 2026-12-11-m-verify-signature

## What was reviewed

- `git diff <sha> -- . ':!.sdlc'`: `tsconfig.json` (adds `"types": ["node"]`)
- Untracked: `src/hmac-crypto.ts`, `src/hmac-crypto.test.ts`
- Against: change file (AC-001 to AC-006, Decisions, Must never break, Failure modes), state file (Public Surface, Deviations), `docs/sdlc/constitution.md`, plugin `recurring-defects.md` (there is no `docs/sdlc/recurring-defects.md`), `.sdlc/config.json` (no `rules.review`), `tsconfig.build.json`, `src/index.ts`.
- No objects file, so the domain model check does not apply.
- `pnpm test`: 2 files, 7 tests pass.

## Checks that found nothing

- **Never throws:** non-string arguments are rejected by the `typeof` guard before anything else runs. After that, `secret` is a non-empty string and `signature` matches `/^[0-9a-fA-F]{64}$/`, so `createHmac` cannot throw and `Buffer.from(signature, "hex")` always gives 32 bytes. `timingSafeEqual` gets two 32-byte buffers, so its RangeError cannot happen.
- **Accepts only the exact digest:** the regex is anchored and has no `m` flag, so `$` does not match before a trailing `\n` (the test covers this). Case-insensitive hex is accepted as the spec decided. Prefixes, whitespace and multi-byte characters are rejected.
- **No short-circuit compare:** the code uses only `timingSafeEqual`, with no `===` or `Buffer.equals` on digests. The early returns depend only on the format of the input, never on the secret or the digest.
- **No logging:** nothing logs, and there are no error messages.
- **No runtime dependency:** `package.json` is unchanged. Only `node:crypto` is used.
- **Public surface:** the only export is `verifySignature`, which matches `## Public Surface`. It is not re-exported from `src/index.ts`, as the spec decided.
- **tsconfig deviation:** `types: ["node"]` is stated and justified in Deviations. It adds no dependency (`@types/node` was already a dev dependency), and `tsconfig.build.json` inherits it. None of the recurring-defect entries match (it is not a manifest field or a new dev dependency).
- **Constitution V:** the inline comment explains why, and the doc comment is one line.
- **Recurring defects:** none apply. There are no file writes, no user-facing errors and no stored data.

## High

None.

## Medium

### M1 (bug): spec decisions with no test, so the UTF-8 encoding and the valid empty payload are unpinned. Confidence 85.

- **Requirement:** Must never break, "never accepted unless it is exactly the 32-byte HMAC-SHA256 of the **UTF-8** payload". Decisions table, "An empty `payload` is valid" and "The payload is hashed as UTF-8".
- **Where:** `src/hmac-crypto.ts`, the `.update(payload, "utf8")` line. `src/hmac-crypto.test.ts` has no test for either behaviour:
  - Every payload in the tests is ASCII: the RFC 4231 vector and `PAYLOAD`. Changing `"utf8"` to `"latin1"` or `"ascii"` would still pass every test. The ASCII-only test helper `sign()` (line 10) uses the same encoding call as the code under test, so it could never catch the change.
  - No test checks that `verifySignature("", sign("", SECRET), SECRET)` is `true`. A later `if (payload === "") return false` (a plausible over-eager "malformed input" guard) would pass every test.
- **Class:** behaviours stated in the spec's Decisions table and Must-never-break lines with no test behind them. These two are the only unpinned ones I found. Every other decision (uppercase hex, empty secret, non-string arguments, 64-char regex, `timingSafeEqual`) is tested.
- **Test gap rating:** 6.
- **Fix:**
  - Add a test with a non-ASCII payload (for example `"héllo €"`) checked against a **hard-coded** hex digest computed outside the code under test. This works the same way as AC-001's RFC vector. Also assert that the same digest is rejected for the latin1 reading of the payload, if useful.
  - Add one assertion that an empty payload with its correct signature returns `true`.
- **What the fix must keep working:** test-only change. `src/hmac-crypto.test.ts` is under the test lock (sha256 in the state file), so the lock hash needs updating through the normal process. The `vi.mock("node:crypto")` passthrough must stay so AC-006 still works.

## Low

### L1: a lone-surrogate payload collides with U+FFFD. Confidence 60. Not a bug, ticket.

- **Where:** `src/hmac-crypto.ts`, `.update(payload, "utf8")`.
- **What happens:** Node encodes a lone UTF-16 surrogate (for example `"\uD800"`) as `EF BF BD`, the encoding of U+FFFD. So distinct strings such as `"a\uD800"` and `"a�"` produce the same HMAC, and a signature over one verifies the other. The spec's "UTF-8 payload" is undefined for such strings. The impact is small: a payload decoded from bytes never contains a lone surrogate, and the signer must have signed the replacement bytes.
- **Probe to settle whether it matters:** `verifySignature("\uD800", sign("�", s), s) === true`.
- **Fix, if wanted:** return `false` when `payload.isWellFormed()` is false (Node 20+). This keeps "false on malformed input" and closes the whole class of ill-formed UTF-16. Decide in Define. It is not required by any current AC.

## Fix in passing

None.

VERDICT: FAIL — M1

### Report 2: code review, round 2

# Code review, round 2 (closing check): 2026-12-11-m-verify-signature

## What was reviewed

- Round 1 report: `.sdlc/.work/findings/2026-12-11-m-verify-signature/code-reviewer-r1.md` (M1 bug, L1 ticket). Security S-01 and S-02 are being ticketed, so this round does not check them.
- Reviewed tree <sha>: `git diff <sha> -- . ':!.sdlc'` (`tsconfig.json` only), plus the untracked `src/hmac-crypto.ts`, `src/hmac-crypto.test.ts` and the fix `src/hmac-crypto.encoding.test.ts`.
- Against: the change file (Decisions, Must never break, AC-001 to AC-006), the state file (Test lock, Deviations), `tsconfig.build.json`, `package.json`.
- `pnpm test`: 3 files, 9 tests, all pass.

## Round 1 findings

### M1: is it gone? Yes, in every instance.

Round 1 found two decisions with no test behind them. Both are now pinned.

- **UTF-8 hashing:** `src/hmac-crypto.encoding.test.ts:6-9` checks `"héllo €"` under key `"k"` against a hard-coded digest. The digest comes from openssl, not from the code under test, so it does not have the old `sign()` helper's problem of checking the code with itself. The test passes against `.update(payload, "utf8")`, so the hard-coded value is the UTF-8 digest. `é` is `C3 A9` in UTF-8 but `E9` in latin1, and `€` has no latin1 or ascii form. A change to `"latin1"`, `"ascii"` or `"binary"` would therefore change the bytes that get hashed and fail this test. The test now tells UTF-8 apart from the other encodings.
- **Empty payload:** `src/hmac-crypto.encoding.test.ts:11-14` checks that `verifySignature("", <hard-coded digest>, "k")` is `true`. An over-eager `payload === ""` guard would now fail this test.
- **The rest of the class:** I checked the Decisions table and the Must-never-break lines again. Every other rule already has a test: the 64-hex regex, uppercase hex, empty secret, non-string arguments, `timingSafeEqual` on 32 bytes, and no re-export (checked by inspection). There is no other unpinned rule.

### L1: the lone surrogate collides with U+FFFD

The code has not changed, so this is still open. It is being ticketed as planned. It is not re-scored here.

## Could the fix have added a bug?

None found.

- **Test only:** `src/hmac-crypto.ts` is unchanged from round 1.
- **Test lock kept:** the sha256 of `src/hmac-crypto.test.ts` is still `<sha>…261dc`, matching the lock. The fix added a new file and left the locked one alone, as the Deviations entry says.
- **The AC-006 mock is not affected:** the new file has no `vi.mock`. Vitest isolates mocks per file, so the `timingSafeEqual` spy in `hmac-crypto.test.ts` is unaffected, and its `toHaveBeenCalledTimes(1)` still passes.
- **Kept out of the build:** the file name matches `src/**/*.test.ts`, which `tsconfig.build.json` excludes, so it does not get into `dist`. The ESM import `./hmac-crypto.js` follows the existing convention.
- **No new dependency:** it imports only from `vitest`.

## High

None.

## Medium

None.

## Low

### L2: the new test file is not under the test lock. Confidence 55 (unconfirmed). Ticket, not a bug.

- **Where:** state file `## Test lock` lists only `src/hmac-crypto.test.ts`. `src/hmac-crypto.encoding.test.ts` now carries the only test of the UTF-8 rule in Must never break, and it is not locked.
- **Effect:** a later change could weaken or delete those two tests and the lock would not catch it. Whether the process expects files added after Build to be locked is a process question.
- **Fix, if wanted:** add a sha256 line for `src/hmac-crypto.encoding.test.ts` to `## Test lock`.

## Fix in passing

None.

VERDICT: PASS

### Report 3: security review, round 1

# Security review, round 1: 2026-12-11-m-verify-signature

## What was reviewed

- `git diff <sha> -- . ':!.sdlc'`: `tsconfig.json` (adds `compilerOptions.types: ["node"]`)
- Untracked: `src/hmac-crypto.ts`, `src/hmac-crypto.test.ts`
- Against: change file `docs/sdlc/changes/2026-12-11-m-verify-signature.md` (AC-001 to AC-006, Must never break, Failure modes), state file, `docs/sdlc/constitution.md`, `recurring-defects.md`
- `pnpm test`: 2 files, 7 tests, all pass.

## What was checked, and what held up

- **Constant-time compare (AC-006, Must never break 3):** `timingSafeEqual(expected, Buffer.from(signature, "hex"))` at `src/hmac-crypto.ts:15`. No `===`, `Buffer.equals` or early return on the digest. The earlier returns (type check, empty secret, regex) depend only on the format of the input, not on the secret or the expected digest, so they leak nothing an attacker doesn't already know.
- **Never throws (Must never break 1):** the `typeof` checks run first, so `undefined`, `null`, numbers, objects, `Buffer`, `Symbol` and boxed `String` all return `false` before any `node:crypto` call. Once the regex passes, `Buffer.from(sig, "hex")` is always 32 bytes and `digest()` is always 32 bytes, so `timingSafeEqual` can't hit its RangeError. `createHmac("sha256", <non-empty string>)` and `.update(<string>, "utf8")` don't throw for any string, lone surrogates included.
- **Hex parsing and regex anchoring:** `/^[0-9a-fA-F]{64}$/` has no `m` flag, so `$` matches only at the end of the input. Unlike PCRE or Python, JS `$` doesn't match before a trailing `\n` (the test covers `good + "\n"`). `[0-9]` is ASCII only (no `u`/`v` flag that would widen it, and `\d` isn't used), so fullwidth digits and other Unicode digits are rejected. Odd length, `0x` prefix, whitespace and multi-byte characters all fail the regex before `Buffer.from` can truncate them. The regex is linear (no nested quantifiers), so there's no ReDoS.
- **Empty secret (AC-005):** rejected at line 10, before the HMAC.
- **Secret leakage (Must never break 4):** no logging, no error messages, no thrown errors. Neither the secret nor the digest leaves the function except as the boolean.
- **Dependencies (constitution II):** only `node:crypto`. No manifest or lockfile change. The `tsconfig.json` `types: ["node"]` change is explained in Deviations, adds no dependency and has no security impact.
- **Injection, SSRF, XSS, deserialization, shell, file path or database:** none in this change.
- **Recurring defects:** none apply (no user-facing errors, no writes, no stored data, no new dependency or manifest field).

## High

None.

## Medium

None.

## Low

### S-01: Payloads that differ only in lone surrogates vs U+FFFD share a signature (confidence 60, unconfirmed)

`src/hmac-crypto.ts:14`. `.update(payload, "utf8")` encodes each lone UTF-16 surrogate (for example `"\uD800"`) as `EF BF BD`, the same bytes as `"�"`. So `verifySignature("a\uD800", sig, k)` returns `true` for the signature of `"a�"`, even though the two JS strings are different and could parse into different values downstream. This doesn't break the spec as written: "the UTF-8 payload" is the bytes Node produces, and a signer using `createHmac(...).update(str, "utf8")` gets the same bytes. In practice callers pass a body that was decoded from bytes, and decoding never produces a lone surrogate, so the impact is low. It is still a gap between "the string is authentic" and "its UTF-8 encoding is authentic" that the spec doesn't mention.
- Probe to settle: `verifySignature("a\uD800", createHmac("sha256","k").update("a�","utf8").digest("hex"), "k")`. I expect `true`.
- Fix (choose one, which is the user's call): (a) record in the change file's Decisions that payloads are compared after UTF-8 encoding, so lone surrogates are normalized to U+FFFD; or (b) return `false` when `payload` (and `secret`) is not well-formed (`!payload.isWellFormed()`, available in Node 20+), with a test for it. Ticket. Not a bug in the spec's terms.

### S-02: The AC-006 test doesn't tie the result to `timingSafeEqual` (confidence 70)

`src/hmac-crypto.test.ts:66-74`. The test checks that `timingSafeEqual` was called once with two 32-byte buffers. It doesn't check that the function returns that call's result, or that the buffers are the expected digest and the decoded signature. An implementation that calls `timingSafeEqual` and then decides with `expected.toString("hex") === signature.toLowerCase()`, or passes two unrelated 32-byte buffers, would still pass. That would break Must never break 3 without any test failing. Test gap rated 3: the code is correct today, and AC-003's return-value checks catch most regressions.
- Fix: make the mock return a sentinel (`mock.mockReturnValueOnce(true)`) for a non-matching signature and assert that `verifySignature` returns `true`. Also assert `b` equals `Buffer.from("0".repeat(64), "hex")` and `a` equals the expected HMAC digest. Ticket.

## Fix in passing

None.

VERDICT: PASS
