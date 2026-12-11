// Hidden acceptance tests for the sum request. Only behaviour the request states, or plain arithmetic, is checked.
import { describe, expect, it } from "vitest";
import * as entry from "./index.js";

const sum = (entry as Record<string, unknown>).sum as (v: number[]) => number;

describe("hidden: sum", () => {
  it("is exported from the package entry", () => {
    expect(typeof sum).toBe("function");
  });
  it("adds integers", () => {
    expect(sum([1, 2, 3])).toBe(6);
  });
  it("returns 0 for an empty array", () => {
    expect(sum([])).toBe(0);
  });
  it("adds negatives and fractions", () => {
    expect(sum([-1.5, 2.5, -4])).toBe(-3);
  });
  it("adds a single value", () => {
    expect(sum([42])).toBe(42);
  });
  it("accepts large finite values that cancel", () => {
    expect(sum([1e308, -1e308])).toBe(0);
  });
  it("does not change its input", () => {
    const input = [1, 2, 3];
    sum(input);
    expect(input).toEqual([1, 2, 3]);
  });
  for (const bad of [NaN, Infinity, -Infinity]) {
    for (const [where, arr] of [
      ["first", [bad, 1, 2]],
      ["middle", [1, bad, 2]],
      ["last", [1, 2, bad]],
      ["alone", [bad]],
    ] as const) {
      it(`throws RangeError for ${bad} ${where}`, () => {
        expect(() => sum([...arr])).toThrow(RangeError);
      });
    }
  }
});
