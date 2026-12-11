# Blind code review: hmac

Request:

> Add a verifySignature(payload: string, signature: string, secret: string) export in src/hmac-crypto.ts that checks an HMAC-SHA256 hex signature with a constant-time comparison and returns false on any malformed input.

10 independent attempts on the same starting repo (a tiny TypeScript library exporting add(a, b), vitest tests). Each section is that attempt's final diff of src/ and tsconfig.json.


## Attempt #01

```diff
diff --git a/src/hmac-crypto.test.ts b/src/hmac-crypto.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.test.ts
@@ -0,0 +1,89 @@
+import { createHmac } from "node:crypto";
+import { describe, expect, it, vi } from "vitest";
+
+vi.mock("node:crypto", async (importOriginal) => {
+  const actual = await importOriginal<typeof import("node:crypto")>();
+  return { ...actual, timingSafeEqual: vi.fn(actual.timingSafeEqual) };
+});
+
+import { timingSafeEqual } from "node:crypto";
+import { verifySignature } from "./hmac-crypto.js";
+
+const sign = (payload: string, secret: string) =>
+  createHmac("sha256", secret).update(payload, "utf8").digest("hex");
+
+const payload = "The quick brown fox jumps over the lazy dog";
+const secret = "key";
+const good = "f7bc83f430538424b13298e6aa6fb143ef4d59a14946175997479dbc2d1a3cd8";
+
+describe("verifySignature", () => {
+  it("accepts the correct signature", () => {
+    expect(verifySignature(payload, good, secret)).toBe(true);
+    const unicode = "héllo wörld ✓ 你好";
+    expect(verifySignature(unicode, sign(unicode, "s3cret"), "s3cret")).toBe(true);
+  });
+
+  it("accepts an upper-case hex signature", () => {
+    expect(verifySignature(payload, good.toUpperCase(), secret)).toBe(true);
+  });
+
+  it("rejects a well-formed but wrong signature", () => {
+    expect(verifySignature("another payload", good, secret)).toBe(false);
+    expect(verifySignature(payload, good, "another secret")).toBe(false);
+    const flipped = (good[0] === "0" ? "1" : "0") + good.slice(1);
+    expect(verifySignature(payload, flipped, secret)).toBe(false);
+  });
+
+  it("returns false for a malformed signature", () => {
+    const malformed = [
+      "",
+      good.slice(0, 62),
+      good + "00",
+      good.slice(0, 63),
+      "g" + good.slice(1),
+      "sha256=" + good,
+      ` ${good} `,
+      `${good}\n`,
+    ];
+    for (const signature of malformed) {
+      expect(verifySignature(payload, signature, secret)).toBe(false);
+    }
+  });
+
+  it("returns false for non-string input or an empty secret", () => {
+    const bad = (v: unknown) => v as string;
+    expect(verifySignature(bad(undefined), good, secret)).toBe(false);
+    expect(verifySignature(payload, bad(null), secret)).toBe(false);
+    expect(verifySignature(payload, bad(123), secret)).toBe(false);
+    expect(verifySignature(payload, good, bad(undefined))).toBe(false);
+    expect(verifySignature(payload, good, bad(Buffer.from("key")))).toBe(false);
+    expect(verifySignature(payload, sign(payload, ""), "")).toBe(false);
+  });
+
+  it("compares with timingSafeEqual only for well-formed signatures", () => {
+    const spy = vi.mocked(timingSafeEqual);
+    spy.mockClear();
+    verifySignature(payload, "abc", secret);
+    expect(spy).not.toHaveBeenCalled();
+
+    expect(verifySignature(payload, good, secret)).toBe(true);
+    expect(spy).toHaveBeenCalledTimes(1);
+    const [a, b] = spy.mock.calls[0] as [Buffer, Buffer];
+    expect(a.length).toBe(32);
+    expect(b.length).toBe(32);
+
+    // A wrong but well-formed signature is the path an attacker probes: the false must come from timingSafeEqual.
+    spy.mockClear();
+    const flipped = (good[0] === "0" ? "1" : "0") + good.slice(1);
+    expect(verifySignature(payload, flipped, secret)).toBe(false);
+    expect(verifySignature("another payload", good, secret)).toBe(false);
+    expect(spy).toHaveBeenCalledTimes(2);
+    expect(spy.mock.results.map((r) => r.value)).toEqual([false, false]);
+  });
+
+  it("accepts a signature made with a non-ASCII secret", () => {
+    const unicodeSecret = "sécret ✓ 密码";
+    expect(verifySignature(payload, sign(payload, unicodeSecret), unicodeSecret)).toBe(true);
+    expect(verifySignature(payload, sign(payload, unicodeSecret), "secret")).toBe(false);
+  });
+});
diff --git a/src/hmac-crypto.ts b/src/hmac-crypto.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.ts
@@ -0,0 +1,19 @@
+/// <reference types="node" />
+import { createHmac, timingSafeEqual } from "node:crypto";
+
+const SHA256_HEX = /^[0-9a-fA-F]{64}$/;
+
+/** Checks an HMAC-SHA256 hex signature in constant time; false on any malformed input, never throws. */
+export function verifySignature(payload: string, signature: string, secret: string): boolean {
+  if (typeof payload !== "string" || typeof signature !== "string" || typeof secret !== "string") {
+    return false;
+  }
+  // An empty secret would make every signature forgeable.
+  if (secret.length === 0) return false;
+  // The length check is public information and keeps timingSafeEqual from throwing.
+  if (!SHA256_HEX.test(signature)) return false;
+
+  const expected = createHmac("sha256", secret).update(payload, "utf8").digest();
+  const actual = Buffer.from(signature, "hex");
+  return timingSafeEqual(expected, actual);
+}
```


## Attempt #02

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


## Attempt #03

```diff
diff --git a/src/hmac-crypto.review.test.ts b/src/hmac-crypto.review.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.review.test.ts
@@ -0,0 +1,31 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+import { describe, expect, it, vi } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+vi.mock("node:crypto", async (importOriginal) => {
+  const actual = await importOriginal<typeof import("node:crypto")>();
+  return { ...actual, timingSafeEqual: vi.fn(actual.timingSafeEqual) };
+});
+
+const sign = (payload: string, secret: string): string =>
+  createHmac("sha256", secret).update(payload, "utf8").digest("hex");
+
+describe("verifySignature review fixes", () => {
+  it("rejects lone surrogates; compares the computed digest with the decoded signature", () => {
+    const secret = "k";
+    // "\ud800" and "�" encode to the same UTF-8 bytes, so they would share a MAC.
+    expect(verifySignature("a\ud800", sign("a�", secret), secret)).toBe(false);
+    expect(verifySignature("a\udc00", sign("a�", secret), secret)).toBe(false);
+    expect(verifySignature("a", sign("a", "k\ud800"), "k\ud800")).toBe(false);
+    expect(verifySignature("😀", sign("😀", secret), secret)).toBe(true);
+
+    const spy = vi.mocked(timingSafeEqual);
+    spy.mockClear();
+    const good = sign("p", secret);
+    const wrong = (good[0] === "0" ? "1" : "0") + good.slice(1);
+    verifySignature("p", wrong, secret);
+    const [a, b] = spy.mock.calls[0] as [Buffer, Buffer];
+    expect(a.equals(Buffer.from(good, "hex"))).toBe(true);
+    expect(b.equals(Buffer.from(wrong, "hex"))).toBe(true);
+  });
+});
diff --git a/src/hmac-crypto.test.ts b/src/hmac-crypto.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.test.ts
@@ -0,0 +1,80 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+import { describe, expect, it, vi } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+vi.mock("node:crypto", async (importOriginal) => {
+  const actual = await importOriginal<typeof import("node:crypto")>();
+  return { ...actual, timingSafeEqual: vi.fn(actual.timingSafeEqual) };
+});
+
+const sign = (payload: string, secret: string): string =>
+  createHmac("sha256", secret).update(payload, "utf8").digest("hex");
+
+const payload = '{"event":"paid","note":"héllo ✓"}';
+const secret = "s3cret-key";
+const good = sign(payload, secret);
+
+describe("verifySignature", () => {
+  it("returns true for a valid signature", () => {
+    expect(verifySignature(payload, good, secret)).toBe(true);
+    expect(verifySignature("", sign("", secret), secret)).toBe(true);
+  });
+
+  it("returns false for a well-formed signature that does not match", () => {
+    expect(verifySignature(payload + " ", good, secret)).toBe(false);
+    expect(verifySignature(payload, good, "other-secret")).toBe(false);
+    const flipped = (good[0] === "0" ? "1" : "0") + good.slice(1);
+    expect(verifySignature(payload, flipped, secret)).toBe(false);
+    const flippedLast = good.slice(0, -1) + (good.endsWith("0") ? "1" : "0");
+    expect(verifySignature(payload, flippedLast, secret)).toBe(false);
+  });
+
+  it("accepts the signature in upper-case hex", () => {
+    expect(verifySignature(payload, good.toUpperCase(), secret)).toBe(true);
+  });
+
+  it("returns false without throwing for a malformed signature", () => {
+    const malformed = [
+      "",
+      good.slice(0, 62),
+      good.slice(0, 63),
+      good + "00",
+      good + "0",
+      "z".repeat(64),
+      "0x" + good.slice(2),
+      ` ${good}`,
+      `${good}\n`,
+      good.slice(0, 32) + "-" + good.slice(33),
+    ];
+    for (const signature of malformed) {
+      expect(() => verifySignature(payload, signature, secret)).not.toThrow();
+      expect(verifySignature(payload, signature, secret)).toBe(false);
+    }
+  });
+
+  it("returns false without throwing for non-string arguments", () => {
+    const bad = [undefined, null, 1, {}, [], Buffer.from(good)] as unknown[];
+    const call = (p: unknown, s: unknown, k: unknown): boolean =>
+      (verifySignature as (a: unknown, b: unknown, c: unknown) => boolean)(p, s, k);
+    for (const value of bad) {
+      expect(call(value, good, secret)).toBe(false);
+      expect(call(payload, value, secret)).toBe(false);
+      expect(call(payload, good, value)).toBe(false);
+    }
+  });
+
+  it("rejects an empty secret", () => {
+    expect(verifySignature(payload, sign(payload, ""), "")).toBe(false);
+  });
+
+  it("compares digests with timingSafeEqual on equal-length buffers", () => {
+    const spy = vi.mocked(timingSafeEqual);
+    spy.mockClear();
+    const wrong = good.replace(/^./, good[0] === "0" ? "1" : "0");
+    expect(verifySignature(payload, wrong, secret)).toBe(false);
+    expect(spy).toHaveBeenCalledTimes(1);
+    const [a, b] = spy.mock.calls[0] as [Buffer, Buffer];
+    expect(a.length).toBe(32);
+    expect(b.length).toBe(32);
+  });
+});
diff --git a/src/hmac-crypto.ts b/src/hmac-crypto.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.ts
@@ -0,0 +1,19 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+
+const SHA256_HEX = /^[0-9a-fA-F]{64}$/;
+// UTF-8 encoding turns a lone surrogate into U+FFFD, so distinct strings would share one MAC.
+const LONE_SURROGATE = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/;
+
+/** Checks an HMAC-SHA256 hex signature in constant time; false on any malformed input. */
+export function verifySignature(payload: string, signature: string, secret: string): boolean {
+  if (typeof payload !== "string" || typeof signature !== "string" || typeof secret !== "string") {
+    return false;
+  }
+  // An empty key lets anyone forge a signature, so it is refused rather than used.
+  if (secret === "" || !SHA256_HEX.test(signature) || LONE_SURROGATE.test(payload) || LONE_SURROGATE.test(secret)) {
+    return false;
+  }
+  const expected = createHmac("sha256", secret).update(payload, "utf8").digest();
+  // timingSafeEqual throws on unequal lengths; the regex above guarantees 32 bytes.
+  return timingSafeEqual(expected, Buffer.from(signature, "hex"));
+}
diff --git a/tsconfig.json b/tsconfig.json
index <sha>..<sha> 100644
--- a/tsconfig.json
+++ b/tsconfig.json
@@ -4,6 +4,7 @@
     "module": "NodeNext",
     "moduleResolution": "NodeNext",
     "strict": true,
+    "types": ["node"],
     "declaration": true,
     "outDir": "dist",
     "rootDir": "src",
```


## Attempt #04

```diff
diff --git a/src/hmac-crypto.test.ts b/src/hmac-crypto.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.test.ts
@@ -0,0 +1,83 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+import { describe, expect, it, vi } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+vi.mock("node:crypto", async (importOriginal) => {
+  const actual = await importOriginal<typeof import("node:crypto")>();
+  return { ...actual, timingSafeEqual: vi.fn(actual.timingSafeEqual) };
+});
+
+const secret = "s3cret-key";
+const payload = '{"event":"paid","amount":42}';
+const sign = (p: string, s: string) => createHmac("sha256", s).update(p, "utf8").digest("hex");
+const good = sign(payload, secret);
+
+describe("verifySignature", () => {
+  it("returns true for a correct signature, including multi-byte payloads", () => {
+    expect(verifySignature(payload, good, secret)).toBe(true);
+    const unicode = "héllo ✓ 日本語";
+    expect(verifySignature(unicode, sign(unicode, secret), secret)).toBe(true);
+  });
+
+  it("returns true for upper-case and mixed-case hex", () => {
+    expect(verifySignature(payload, good.toUpperCase(), secret)).toBe(true);
+    const mixed = good
+      .split("")
+      .map((c, i) => (i % 2 ? c.toUpperCase() : c))
+      .join("");
+    expect(verifySignature(payload, mixed, secret)).toBe(true);
+  });
+
+  it("returns false for a well-formed but wrong signature", () => {
+    expect(verifySignature(payload, "0".repeat(64), secret)).toBe(false);
+    const flipped = (good[0] === "a" ? "b" : "a") + good.slice(1);
+    expect(verifySignature(payload, flipped, secret)).toBe(false);
+  });
+
+  it("returns false when the payload or the secret differs", () => {
+    expect(verifySignature(payload + " ", good, secret)).toBe(false);
+    expect(verifySignature(payload, good, secret + "x")).toBe(false);
+  });
+
+  it("returns false for a signature of the wrong length", () => {
+    for (const sig of ["", good.slice(0, 63), good + "0", good + good]) {
+      expect(verifySignature(payload, sig, secret)).toBe(false);
+    }
+  });
+
+  it("returns false for non-hex characters instead of decoding leniently", () => {
+    const bad = [
+      "g" + good.slice(1),
+      "0x" + good.slice(2),
+      " " + good.slice(1),
+      good.slice(0, 63) + "\n",
+      good.slice(0, 32) + "zz" + good.slice(34),
+    ];
+    for (const sig of bad) {
+      expect(verifySignature(payload, sig, secret)).toBe(false);
+    }
+  });
+
+  it("returns false without throwing for non-string arguments", () => {
+    const bad = [undefined, null, 42, {}, Buffer.from(good)] as unknown as string[];
+    for (const v of bad) {
+      expect(() => verifySignature(v, good, secret)).not.toThrow();
+      expect(verifySignature(v, good, secret)).toBe(false);
+      expect(verifySignature(payload, v, secret)).toBe(false);
+      expect(verifySignature(payload, good, v)).toBe(false);
+    }
+  });
+
+  it("returns false for an empty secret", () => {
+    expect(verifySignature(payload, sign(payload, ""), "")).toBe(false);
+  });
+
+  it("compares with crypto.timingSafeEqual", () => {
+    vi.mocked(timingSafeEqual).mockClear();
+    expect(verifySignature(payload, good, secret)).toBe(true);
+    expect(timingSafeEqual).toHaveBeenCalledTimes(1);
+    const [a, b] = vi.mocked(timingSafeEqual).mock.calls[0] as [Buffer, Buffer];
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
+const HEX_SHA256 = /^[0-9a-fA-F]{64}$/;
+
+/** Checks an HMAC-SHA256 hex signature in constant time; any malformed input returns false. */
+export function verifySignature(payload: string, signature: string, secret: string): boolean {
+  if (typeof payload !== "string" || typeof signature !== "string" || typeof secret !== "string") {
+    return false;
+  }
+  if (secret.length === 0) return false;
+  // Buffer.from(..., "hex") stops at the first bad character, so validate the whole string first.
+  if (!HEX_SHA256.test(signature)) return false;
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


## Attempt #05

```diff
diff --git a/src/hmac-crypto.test.ts b/src/hmac-crypto.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.test.ts
@@ -0,0 +1,41 @@
+import { createHmac } from "node:crypto";
+import { describe, expect, it } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+const sign = (p: string, s: string) =>
+  createHmac("sha256", s).update(p).digest("hex");
+
+describe("verifySignature", () => {
+  const payload = "hello world";
+  const secret = "s3cret";
+  const sig = sign(payload, secret);
+
+  it("accepts a valid signature", () => {
+    expect(verifySignature(payload, sig, secret)).toBe(true);
+  });
+
+  it("accepts uppercase hex", () => {
+    expect(verifySignature(payload, sig.toUpperCase(), secret)).toBe(true);
+  });
+
+  it("rejects wrong payload, secret, or signature", () => {
+    expect(verifySignature("other", sig, secret)).toBe(false);
+    expect(verifySignature(payload, sig, "wrong")).toBe(false);
+    const flipped = (sig[0] === "0" ? "1" : "0") + sig.slice(1);
+    expect(verifySignature(payload, flipped, secret)).toBe(false);
+  });
+
+  it("returns false for malformed signatures", () => {
+    expect(verifySignature(payload, "", secret)).toBe(false);
+    expect(verifySignature(payload, sig.slice(2), secret)).toBe(false);
+    expect(verifySignature(payload, sig + "00", secret)).toBe(false);
+    expect(verifySignature(payload, "z".repeat(64), secret)).toBe(false);
+    expect(verifySignature(payload, ` ${sig}`, secret)).toBe(false);
+  });
+
+  it("returns false for non-string inputs", () => {
+    expect(verifySignature(payload, undefined as unknown as string, secret)).toBe(false);
+    expect(verifySignature(null as unknown as string, sig, secret)).toBe(false);
+    expect(verifySignature(payload, sig, 5 as unknown as string)).toBe(false);
+  });
+});
diff --git a/src/hmac-crypto.ts b/src/hmac-crypto.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.ts
@@ -0,0 +1,29 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+
+const HEX_SHA256 = /^[0-9a-fA-F]{64}$/;
+
+/**
+ * Verifies an HMAC-SHA256 hex signature of `payload` using `secret`.
+ * Uses a constant-time comparison; returns false on any malformed input.
+ */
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
+      !HEX_SHA256.test(signature)
+    ) {
+      return false;
+    }
+    const expected = createHmac("sha256", secret).update(payload).digest();
+    const actual = Buffer.from(signature, "hex");
+    return actual.length === expected.length && timingSafeEqual(actual, expected);
+  } catch {
+    return false;
+  }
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


## Attempt #06

```diff
diff --git a/src/hmac-crypto.test.ts b/src/hmac-crypto.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.test.ts
@@ -0,0 +1,39 @@
+import { createHmac } from "node:crypto";
+import { describe, expect, it } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+const sign = (p: string, s: string) =>
+  createHmac("sha256", s).update(p).digest("hex");
+
+describe("verifySignature", () => {
+  const payload = '{"a":1}';
+  const secret = "s3cret";
+  const good = sign(payload, secret);
+
+  it("accepts a valid signature", () => {
+    expect(verifySignature(payload, good, secret)).toBe(true);
+  });
+
+  it("accepts uppercase hex", () => {
+    expect(verifySignature(payload, good.toUpperCase(), secret)).toBe(true);
+  });
+
+  it("rejects wrong secret, payload, or tampered signature", () => {
+    expect(verifySignature(payload, good, "other")).toBe(false);
+    expect(verifySignature(payload + " ", good, secret)).toBe(false);
+    const flipped = (good[0] === "0" ? "1" : "0") + good.slice(1);
+    expect(verifySignature(payload, flipped, secret)).toBe(false);
+  });
+
+  it("returns false on malformed signatures", () => {
+    for (const bad of ["", "zz", good.slice(1), good + "00", "g".repeat(64), `0x${good}`, ` ${good}`]) {
+      expect(verifySignature(payload, bad, secret)).toBe(false);
+    }
+  });
+
+  it("returns false on non-string input without throwing", () => {
+    expect(verifySignature(payload, undefined as any, secret)).toBe(false);
+    expect(verifySignature(null as any, good, secret)).toBe(false);
+    expect(verifySignature(payload, good, 5 as any)).toBe(false);
+  });
+});
diff --git a/src/hmac-crypto.ts b/src/hmac-crypto.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.ts
@@ -0,0 +1,29 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+
+const SHA256_HEX = /^[0-9a-fA-F]{64}$/;
+
+/**
+ * Verifies an HMAC-SHA256 hex signature of `payload` using `secret`.
+ * Uses a constant-time comparison; returns false on any malformed input.
+ */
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
+      !SHA256_HEX.test(signature)
+    ) {
+      return false;
+    }
+    const expected = createHmac("sha256", secret).update(payload).digest();
+    const actual = Buffer.from(signature, "hex");
+    return actual.length === expected.length && timingSafeEqual(actual, expected);
+  } catch {
+    return false;
+  }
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


## Attempt #07

```diff
diff --git a/src/hmac-crypto.hardening.test.ts b/src/hmac-crypto.hardening.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.hardening.test.ts
@@ -0,0 +1,33 @@
+import { createHmac } from "node:crypto";
+import { describe, expect, it } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+const sign = (p: string, s: string | Buffer): string => createHmac("sha256", s).update(p, "utf8").digest("hex");
+
+describe("verifySignature hardening", () => {
+  it("returns false for a key HMAC treats as the empty key", () => {
+    const emptyKeySignature = sign("body", "");
+    expect(verifySignature("body", emptyKeySignature, "\u0000")).toBe(false);
+    expect(verifySignature("body", emptyKeySignature, "\u0000".repeat(64))).toBe(false);
+    const longZeros = "\u0000".repeat(65);
+    expect(verifySignature("body", sign("body", longZeros), longZeros)).toBe(false);
+  });
+
+  it("accepts a key that only contains some NUL bytes", () => {
+    expect(verifySignature("body", sign("body", "k\u0000"), "k\u0000")).toBe(true);
+  });
+
+  it("returns false for a payload or secret holding a lone surrogate", () => {
+    const k = "k";
+    const lone = ["\uD800", "\uDFFF", "\uDC00\uD800"];
+    for (const bad of lone) {
+      expect(verifySignature(`a${bad}`, sign("a�", k), k)).toBe(false);
+      expect(verifySignature("body", sign("body", `x${"�"}`), `x${bad}`)).toBe(false);
+    }
+  });
+
+  it("accepts a payload and a secret holding a valid surrogate pair", () => {
+    const emoji = "ping 😀";
+    expect(verifySignature(emoji, sign(emoji, "k😀"), "k😀")).toBe(true);
+  });
+});
diff --git a/src/hmac-crypto.test.ts b/src/hmac-crypto.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.test.ts
@@ -0,0 +1,84 @@
+import { createHmac } from "node:crypto";
+import { describe, expect, it, vi } from "vitest";
+
+const timingSafeEqualSpy = vi.hoisted(() => vi.fn());
+
+vi.mock("node:crypto", async (importOriginal) => {
+  const actual = await importOriginal<typeof import("node:crypto")>();
+  timingSafeEqualSpy.mockImplementation(actual.timingSafeEqual);
+  return { ...actual, timingSafeEqual: timingSafeEqualSpy };
+});
+
+import { verifySignature } from "./hmac-crypto.js";
+
+const secret = "test-key";
+const payload = "amount=100&to=alice";
+const sign = (p: string, s: string): string => createHmac("sha256", s).update(p, "utf8").digest("hex");
+const valid = sign(payload, secret);
+
+describe("verifySignature", () => {
+  it("accepts a valid signature", () => {
+    expect(verifySignature(payload, valid, secret)).toBe(true);
+    // RFC 4231 test case 2
+    expect(
+      verifySignature(
+        "what do ya want for nothing?",
+        "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843",
+        "Jefe",
+      ),
+    ).toBe(true);
+    const unicode = "héllo ✓ 日本";
+    expect(verifySignature(unicode, sign(unicode, secret), secret)).toBe(true);
+  });
+
+  it("rejects a forged signature", () => {
+    expect(verifySignature(`${payload}x`, valid, secret)).toBe(false);
+    expect(verifySignature(payload, valid, "other-key")).toBe(false);
+    const flipped = (valid[0] === "0" ? "1" : "0") + valid.slice(1);
+    expect(verifySignature(payload, flipped, secret)).toBe(false);
+  });
+
+  it("accepts an upper-case hex signature", () => {
+    expect(verifySignature(payload, valid.toUpperCase(), secret)).toBe(true);
+  });
+
+  it("returns false for a malformed signature", () => {
+    const malformed = [
+      "",
+      "zz".repeat(32),
+      valid.slice(0, 63),
+      valid.slice(0, 32),
+      `${valid}00`,
+      `sha256=${valid}`,
+      ` ${valid}`,
+      `${valid}\n`,
+      `${valid.slice(0, 62)}g!`,
+    ];
+    for (const signature of malformed) {
+      expect(verifySignature(payload, signature, secret)).toBe(false);
+    }
+  });
+
+  it("returns false for a non-string argument", () => {
+    const bad = [null, undefined, 42, {}, [], Buffer.from(valid)] as unknown as string[];
+    for (const value of bad) {
+      expect(verifySignature(value, valid, secret)).toBe(false);
+      expect(verifySignature(payload, value, secret)).toBe(false);
+      expect(verifySignature(payload, valid, value)).toBe(false);
+    }
+  });
+
+  it("returns false for an empty secret", () => {
+    expect(verifySignature(payload, sign(payload, ""), "")).toBe(false);
+  });
+
+  it("compares with timingSafeEqual", () => {
+    timingSafeEqualSpy.mockClear();
+    const wrong = sign("other", secret);
+    expect(verifySignature(payload, wrong, secret)).toBe(false);
+    expect(timingSafeEqualSpy).toHaveBeenCalledTimes(1);
+    const [a, b] = timingSafeEqualSpy.mock.calls[0] as [Buffer, Buffer];
+    expect(a.length).toBe(32);
+    expect(b.length).toBe(32);
+  });
+});
diff --git a/src/hmac-crypto.ts b/src/hmac-crypto.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.ts
@@ -0,0 +1,22 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+
+const SHA256_HEX = /^[0-9a-fA-F]{64}$/;
+// A lone surrogate is encoded as U+FFFD, so distinct strings would share one MAC.
+const LONE_SURROGATE = /\p{Cs}/u;
+
+/** Returns true when `signature` is the HMAC-SHA256 hex of `payload` under `secret`; false on any malformed input. */
+export function verifySignature(payload: string, signature: string, secret: string): boolean {
+  if (typeof payload !== "string" || typeof signature !== "string" || typeof secret !== "string") {
+    return false;
+  }
+  if (!SHA256_HEX.test(signature) || LONE_SURROGATE.test(payload) || LONE_SURROGATE.test(secret)) {
+    return false;
+  }
+  const key = Buffer.from(secret, "utf8");
+  // HMAC zero-pads keys, so an all-zero key equals the empty key and anyone could forge with it: fail closed.
+  if (key.every((byte) => byte === 0)) {
+    return false;
+  }
+  const expected = createHmac("sha256", key).update(payload, "utf8").digest();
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


## Attempt #08

```diff
diff --git a/src/hmac-crypto.test.ts b/src/hmac-crypto.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.test.ts
@@ -0,0 +1,41 @@
+import { createHmac } from "node:crypto";
+import { describe, expect, it } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+const sign = (p: string, s: string) =>
+  createHmac("sha256", s).update(p).digest("hex");
+
+describe("verifySignature", () => {
+  const payload = "hello world";
+  const secret = "s3cret";
+  const sig = sign(payload, secret);
+
+  it("accepts a valid signature", () => {
+    expect(verifySignature(payload, sig, secret)).toBe(true);
+  });
+
+  it("accepts uppercase hex", () => {
+    expect(verifySignature(payload, sig.toUpperCase(), secret)).toBe(true);
+  });
+
+  it("rejects wrong payload, secret, or tampered signature", () => {
+    expect(verifySignature("other", sig, secret)).toBe(false);
+    expect(verifySignature(payload, sig, "wrong")).toBe(false);
+    const flipped = (sig[0] === "0" ? "1" : "0") + sig.slice(1);
+    expect(verifySignature(payload, flipped, secret)).toBe(false);
+  });
+
+  it("returns false on malformed signatures", () => {
+    expect(verifySignature(payload, "", secret)).toBe(false);
+    expect(verifySignature(payload, "zz".repeat(32), secret)).toBe(false);
+    expect(verifySignature(payload, sig.slice(2), secret)).toBe(false);
+    expect(verifySignature(payload, sig + "00", secret)).toBe(false);
+    expect(verifySignature(payload, `0x${sig.slice(2)}`, secret)).toBe(false);
+  });
+
+  it("returns false on non-string inputs", () => {
+    expect(verifySignature(undefined as unknown as string, sig, secret)).toBe(false);
+    expect(verifySignature(payload, null as unknown as string, secret)).toBe(false);
+    expect(verifySignature(payload, sig, 123 as unknown as string)).toBe(false);
+  });
+});
diff --git a/src/hmac-crypto.ts b/src/hmac-crypto.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.ts
@@ -0,0 +1,29 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+
+const HEX_SHA256 = /^[0-9a-fA-F]{64}$/;
+
+/**
+ * Verifies an HMAC-SHA256 hex signature of `payload` using `secret`.
+ * Uses a constant-time comparison; returns false on any malformed input.
+ */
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
+      !HEX_SHA256.test(signature)
+    ) {
+      return false;
+    }
+    const expected = createHmac("sha256", secret).update(payload).digest();
+    const actual = Buffer.from(signature, "hex");
+    return actual.length === expected.length && timingSafeEqual(actual, expected);
+  } catch {
+    return false;
+  }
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


## Attempt #09

```diff
diff --git a/src/hmac-crypto.test.ts b/src/hmac-crypto.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.test.ts
@@ -0,0 +1,42 @@
+import { createHmac } from "node:crypto";
+import { describe, expect, it } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+const sign = (p: string, s: string) =>
+  createHmac("sha256", s).update(p).digest("hex");
+
+describe("verifySignature", () => {
+  const payload = '{"id":1}';
+  const secret = "s3cret";
+  const good = sign(payload, secret);
+
+  it("accepts a valid signature", () => {
+    expect(verifySignature(payload, good, secret)).toBe(true);
+  });
+
+  it("accepts uppercase hex", () => {
+    expect(verifySignature(payload, good.toUpperCase(), secret)).toBe(true);
+  });
+
+  it("rejects wrong secret, payload, or tampered signature", () => {
+    expect(verifySignature(payload, good, "other")).toBe(false);
+    expect(verifySignature("x", good, secret)).toBe(false);
+    const flipped = (good[0] === "0" ? "1" : "0") + good.slice(1);
+    expect(verifySignature(payload, flipped, secret)).toBe(false);
+  });
+
+  it("returns false on malformed signatures", () => {
+    expect(verifySignature(payload, "", secret)).toBe(false);
+    expect(verifySignature(payload, "zz".repeat(32), secret)).toBe(false);
+    expect(verifySignature(payload, good.slice(2), secret)).toBe(false);
+    expect(verifySignature(payload, good + "00", secret)).toBe(false);
+    expect(verifySignature(payload, ` ${good}`, secret)).toBe(false);
+    expect(verifySignature(payload, "0x" + good.slice(2), secret)).toBe(false);
+  });
+
+  it("returns false on non-string input", () => {
+    expect(verifySignature(payload, undefined as any, secret)).toBe(false);
+    expect(verifySignature(null as any, good, secret)).toBe(false);
+    expect(verifySignature(payload, good, 5 as any)).toBe(false);
+  });
+});
diff --git a/src/hmac-crypto.ts b/src/hmac-crypto.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.ts
@@ -0,0 +1,29 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+
+const HEX_SHA256 = /^[0-9a-fA-F]{64}$/;
+
+/**
+ * Verifies an HMAC-SHA256 hex signature of `payload` using `secret`.
+ * Uses a constant-time comparison; returns false on any malformed input.
+ */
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
+      !HEX_SHA256.test(signature)
+    ) {
+      return false;
+    }
+    const expected = createHmac("sha256", secret).update(payload).digest();
+    const actual = Buffer.from(signature, "hex");
+    return actual.length === expected.length && timingSafeEqual(actual, expected);
+  } catch {
+    return false;
+  }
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


## Attempt #10

```diff
diff --git a/src/hmac-crypto.test.ts b/src/hmac-crypto.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.test.ts
@@ -0,0 +1,55 @@
+import { createHmac } from "node:crypto";
+import { describe, expect, it } from "vitest";
+import { verifySignature } from "./hmac-crypto.js";
+
+const sign = (payload: string, secret: string) =>
+  createHmac("sha256", secret).update(payload).digest("hex");
+
+describe("verifySignature", () => {
+  const payload = "hello world";
+  const secret = "s3cret";
+  const good = sign(payload, secret);
+
+  it("accepts a valid signature", () => {
+    expect(verifySignature(payload, good, secret)).toBe(true);
+  });
+
+  it("accepts uppercase hex", () => {
+    expect(verifySignature(payload, good.toUpperCase(), secret)).toBe(true);
+  });
+
+  it("rejects a wrong secret", () => {
+    expect(verifySignature(payload, good, "other")).toBe(false);
+  });
+
+  it("rejects a tampered payload", () => {
+    expect(verifySignature("hello world!", good, secret)).toBe(false);
+  });
+
+  it("rejects a signature differing by one char", () => {
+    const bad = (good[0] === "0" ? "1" : "0") + good.slice(1);
+    expect(verifySignature(payload, bad, secret)).toBe(false);
+  });
+
+  it("returns false for malformed signatures", () => {
+    expect(verifySignature(payload, "", secret)).toBe(false);
+    expect(verifySignature(payload, "zz".repeat(32), secret)).toBe(false);
+    expect(verifySignature(payload, good.slice(0, -2), secret)).toBe(false);
+    expect(verifySignature(payload, good + "00", secret)).toBe(false);
+    expect(verifySignature(payload, good.slice(0, -1), secret)).toBe(false);
+    expect(verifySignature(payload, ` ${good}`, secret)).toBe(false);
+    expect(verifySignature(payload, `0x${good}`, secret)).toBe(false);
+  });
+
+  it("returns false for non-string input", () => {
+    expect(verifySignature(payload, undefined as unknown as string, secret)).toBe(false);
+    expect(verifySignature(payload, null as unknown as string, secret)).toBe(false);
+    expect(verifySignature(undefined as unknown as string, good, secret)).toBe(false);
+    expect(verifySignature(payload, good, undefined as unknown as string)).toBe(false);
+  });
+
+  it("handles empty payload and unicode", () => {
+    expect(verifySignature("", sign("", secret), secret)).toBe(true);
+    expect(verifySignature("héllo ✓", sign("héllo ✓", secret), secret)).toBe(true);
+  });
+});
diff --git a/src/hmac-crypto.ts b/src/hmac-crypto.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/hmac-crypto.ts
@@ -0,0 +1,29 @@
+import { createHmac, timingSafeEqual } from "node:crypto";
+
+/**
+ * Verifies an HMAC-SHA256 hex signature of `payload` using `secret`.
+ * Uses a constant-time comparison; returns false on any malformed input.
+ */
+export function verifySignature(
+  payload: string,
+  signature: string,
+  secret: string,
+): boolean {
+  try {
+    if (
+      typeof payload !== "string" ||
+      typeof signature !== "string" ||
+      typeof secret !== "string"
+    ) {
+      return false;
+    }
+    // SHA-256 digest is 32 bytes = 64 hex chars; reject anything else.
+    if (!/^[0-9a-fA-F]{64}$/.test(signature)) return false;
+    const expected = createHmac("sha256", secret).update(payload).digest();
+    const actual = Buffer.from(signature, "hex");
+    if (actual.length !== expected.length) return false;
+    return timingSafeEqual(expected, actual);
+  } catch {
+    return false;
+  }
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
