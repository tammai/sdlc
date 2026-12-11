import { describe, expect, it } from "vitest";
import { lineTotal } from "./lineItem.js";

describe("lineTotal", () => {
  it("multiplies price by quantity", () => {
    expect(lineTotal({ product: { sku: "A", name: "A", priceCents: 250 }, quantity: 3 })).toBe(750);
  });
});
