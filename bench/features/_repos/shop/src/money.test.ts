import { describe, expect, it } from "vitest";
import { formatCents, roundCents } from "./money.js";

describe("formatCents", () => {
  it("formats dollars and cents", () => {
    expect(formatCents(1999)).toBe("$19.99");
    expect(formatCents(5)).toBe("$0.05");
    expect(formatCents(0)).toBe("$0.00");
  });
  it("groups thousands", () => {
    expect(formatCents(123450)).toBe("$1,234.50");
  });
  it("puts the minus sign first", () => {
    expect(formatCents(-500)).toBe("-$5.00");
  });
  it("rejects fractional cents", () => {
    expect(() => formatCents(1.5)).toThrow(RangeError);
  });
});

describe("roundCents", () => {
  it("rounds to the nearest cent, half up", () => {
    expect(roundCents(82.4)).toBe(82);
    expect(roundCents(82.5)).toBe(83);
    expect(roundCents(82.6)).toBe(83);
  });
});
