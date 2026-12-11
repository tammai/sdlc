import { describe, expect, it } from "vitest";
import { add } from "./index.js";

describe("add", () => {
  it("adds two numbers", () => {
    expect(add(2, 3)).toBe(5);
  });
  it("adds negatives", () => {
    expect(add(-2, -3)).toBe(-5);
  });
});
