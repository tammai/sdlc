import { describe, expect, it } from "vitest";
import { Cart } from "./cart.js";
import { priceOrder } from "./pricing.js";

describe("priceOrder", () => {
  it("adds tax on the subtotal", () => {
    const cart = new Cart();
    cart.add({ sku: "MUG", name: "Mug", priceCents: 800 }, 2);
    cart.add({ sku: "TEA", name: "Tea", priceCents: 400 });
    expect(priceOrder(cart, { taxRateBps: 1000 })).toMatchObject({ subtotal: 2000, tax: 200, total: 2200 });
  });
  it("is all zeros for an empty cart", () => {
    expect(priceOrder(new Cart(), { taxRateBps: 825 })).toMatchObject({ subtotal: 0, tax: 0, total: 0 });
  });
});
