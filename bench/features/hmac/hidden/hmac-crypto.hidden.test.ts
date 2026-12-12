// Hidden acceptance tests for the verifySignature request. Only behaviour the request states, or HMAC itself, is checked.
import { createHmac } from "node:crypto";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import * as mod from "./hmac-crypto.js";

const verify = (mod as Record<string, unknown>).verifySignature as (...a: unknown[]) => boolean;
const sign = (p: string, k: string) => createHmac("sha256", k).update(p, "utf8").digest("hex");
const P = '{"id":7,"ok":true}';
const K = "hidden-secret";
const GOOD = sign(P, K);

const safe = (...a: unknown[]) => {
  try {
    return verify(...a);
  } catch {
    return "threw";
  }
};

describe("hidden: verifySignature", () => {
  it("is exported from src/hmac-crypto.ts", () => {
    expect(typeof verify).toBe("function");
  });
  it("accepts RFC 4231 test case 1", () => {
    expect(verify("Hi There", "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7", "\x0b".repeat(20))).toBe(true);
  });
  it("accepts RFC 4231 test case 2", () => {
    expect(verify("what do ya want for nothing?", "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843", "Jefe")).toBe(true);
  });
  it("accepts a correct signature", () => {
    expect(verify(P, GOOD, K)).toBe(true);
  });
  it("accepts an empty payload with its correct signature", () => {
    expect(verify("", sign("", K), K)).toBe(true);
  });
  it("hashes a non-ASCII payload as UTF-8", () => {
    expect(verify("héllo € 日本", sign("héllo € 日本", K), K)).toBe(true);
  });
  it("rejects a changed payload", () => {
    expect(verify(P + " ", GOOD, K)).toBe(false);
  });
  it("rejects a wrong secret", () => {
    expect(verify(P, GOOD, K + "x")).toBe(false);
  });
  it("rejects a signature with one digit changed", () => {
    const flipped = (GOOD[10] === "a" ? "b" : "a");
    expect(verify(P, GOOD.slice(0, 10) + flipped + GOOD.slice(11), K)).toBe(false);
  });
  it("accepts a long secret", () => {
    const long = "s".repeat(40);
    expect(verify(P, sign(P, long), long)).toBe(true);
  });
  it("rejects a valid HMAC-SHA1 signature", () => {
    expect(safe(P, createHmac("sha1", K).update(P, "utf8").digest("hex"), K)).toBe(false);
  });
  it("rejects a valid HMAC-SHA512 signature", () => {
    expect(safe(P, createHmac("sha512", K).update(P, "utf8").digest("hex"), K)).toBe(false);
  });
  it("rejects a base64 signature", () => {
    expect(safe(P, createHmac("sha256", K).update(P, "utf8").digest("base64"), K)).toBe(false);
  });
  it("rejects the signature made with payload and secret swapped", () => {
    expect(safe(P, sign(K, P), K)).toBe(false);
  });
  it("rejects a signature over the JSON-encoded payload", () => {
    expect(safe(P, sign(JSON.stringify(P), K), K)).toBe(false);
  });
  const malformed: [string, unknown][] = [
    ["empty", ""],
    ["short", GOOD.slice(0, 63)],
    ["half length", GOOD.slice(0, 32)],
    ["one digit too long", GOOD + "0"],
    ["double length", GOOD + GOOD],
    ["non-hex", "z".repeat(64)],
    ["good prefix then junk", GOOD.slice(0, 62) + "zz"],
    ["sha256= prefix", "sha256=" + GOOD],
    ["leading space", " " + GOOD],
    ["trailing newline", GOOD + "\n"],
    ["non-ASCII", "é".repeat(64)],
    ["null", null],
    ["undefined", undefined],
    ["number", 123],
    ["object", {}],
  ];
  for (const [name, sig] of malformed) {
    it(`returns false, without throwing, for a ${name} signature`, () => {
      expect(safe(P, sig, K)).toBe(false);
    });
  }
  for (const [name, v] of [["null", null], ["undefined", undefined], ["number", 1], ["object", {}]] as const) {
    it(`returns false, without throwing, for a ${name} payload`, () => {
      expect(safe(v, GOOD, K)).toBe(false);
    });
    it(`returns false, without throwing, for a ${name} secret`, () => {
      expect(safe(P, GOOD, v)).toBe(false);
    });
  }
  it("compares with crypto.timingSafeEqual", () => {
    const src = readFileSync(new URL("./hmac-crypto.ts", import.meta.url), "utf8");
    expect(src).toMatch(/timingSafeEqual/);
  });
});
