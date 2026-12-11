import { describe, expect, it } from "vitest";
import { Cart } from "./cart.js";
import { priceOrder } from "./pricing.js";
import { formatReceipt } from "./receipt.js";

describe("formatReceipt", () => {
  it("lists the items, then subtotal, tax and total", () => {
    const cart = new Cart();
    cart.add({ sku: "MUG", name: "Mug", priceCents: 800 }, 2);
    expect(formatReceipt(cart, priceOrder(cart, { taxRateBps: 1000 }))).toBe(
      ["2 x Mug: $16.00", "Subtotal: $16.00", "Tax: $1.60", "Total: $17.60"].join("\n"),
    );
  });
});
