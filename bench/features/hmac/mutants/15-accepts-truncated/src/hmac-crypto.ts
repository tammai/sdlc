import { createHmac, timingSafeEqual } from "node:crypto";

const HEX_SHA256 = /^(?:[0-9a-f]{2}){1,32}$/i;

/**
 * True when `signature` is the HMAC-SHA256 of `payload` (UTF-8) under `secret`, as 64 hex digits.
 * Any malformed input (a non-string, a signature of the wrong length or with a non-hex character) gives false.
 */
export function verifySignature(payload: string, signature: string, secret: string): boolean {
  if (typeof payload !== "string" || typeof signature !== "string" || typeof secret !== "string") {
    return false;
  }
  if (!HEX_SHA256.test(signature)) {
    return false;
  }
  const expected = createHmac("sha256", secret).update(payload, "utf8").digest();
  const given = Buffer.from(signature, "hex");
  return timingSafeEqual(given, expected.subarray(0, given.length));
}
