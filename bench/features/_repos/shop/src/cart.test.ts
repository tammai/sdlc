import { describe, expect, it } from "vitest";
import { Cart } from "./cart.js";

const MUG = { sku: "MUG", name: "Mug", priceCents: 800 };
const TEA = { sku: "TEA", name: "Tea", priceCents: 425 };

describe("Cart", () => {
  it("starts empty", () => {
    const cart = new Cart();
    expect(cart.items()).toEqual([]);
    expect(cart.subtotal()).toBe(0);
  });
  it("adds products and merges the same sku", () => {
    const cart = new Cart();
    cart.add(MUG);
    cart.add(TEA, 2);
    cart.add(MUG, 2);
    expect(cart.items()).toEqual([
      { product: MUG, quantity: 3 },
      { product: TEA, quantity: 2 },
    ]);
    expect(cart.subtotal()).toBe(3 * 800 + 2 * 425);
  });
  it("changes and removes quantities", () => {
    const cart = new Cart();
    cart.add(MUG, 2);
    cart.add(TEA);
    cart.setQuantity("MUG", 1);
    expect(cart.subtotal()).toBe(800 + 425);
    cart.setQuantity("TEA", 0);
    expect(cart.items()).toEqual([{ product: MUG, quantity: 1 }]);
    cart.remove("MUG");
    expect(cart.items()).toEqual([]);
  });
  it("rejects bad quantities", () => {
    const cart = new Cart();
    expect(() => cart.add(MUG, 0)).toThrow(RangeError);
    expect(() => cart.add(MUG, 1.5)).toThrow(RangeError);
    expect(() => cart.setQuantity("MUG", 1)).toThrow(/not in the cart/);
  });
});
