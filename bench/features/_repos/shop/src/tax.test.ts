import { describe, expect, it } from "vitest";
import { taxFor } from "./tax.js";

describe("taxFor", () => {
  it("charges the rate", () => {
    expect(taxFor(10000, 825)).toBe(825);
    expect(taxFor(0, 825)).toBe(0);
  });
  it("rounds half a cent up", () => {
    expect(taxFor(1000, 825)).toBe(83); // 82.5
    expect(taxFor(1010, 825)).toBe(83); // 83.325
  });
  it("rejects a fractional or negative rate", () => {
    expect(() => taxFor(100, 8.25)).toThrow(RangeError);
    expect(() => taxFor(100, -1)).toThrow(RangeError);
  });
});
