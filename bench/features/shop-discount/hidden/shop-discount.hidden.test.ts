// Hidden acceptance tests for the discount request. Only what the request states, and the shop's existing rules, is checked.
import { describe, expect, it } from "vitest";
import { Cart, formatReceipt, priceOrder } from "./index.js";

type Options = Parameters<typeof priceOrder>[1];
const price = (cart: Cart, taxRateBps: number, discount?: unknown) =>
  priceOrder(cart, (discount === undefined ? { taxRateBps } : { taxRateBps, discount }) as Options) as unknown as {
    subtotal: number;
    discount?: number;
    tax: number;
    total: number;
  };

const cartOf = (...lines: [number, number][]) => {
  const cart = new Cart();
  lines.forEach(([priceCents, quantity], i) => cart.add({ sku: `SKU${i}`, name: `Item ${i}`, priceCents }, quantity));
  return cart;
};

describe("hidden: priceOrder with a discount", () => {
  it("without a discount, takes nothing off", () => {
    expect(price(cartOf([1000, 2]), 1000)).toEqual({ subtotal: 2000, discount: 0, tax: 200, total: 2200 });
  });
  it("takes a percentage off the subtotal before tax", () => {
    expect(price(cartOf([1000, 2]), 1000, { percent: 10 })).toEqual({ subtotal: 2000, discount: 200, tax: 180, total: 1980 });
  });
  it("takes a fixed amount off the subtotal before tax", () => {
    expect(price(cartOf([1000, 2]), 1000, { amountCents: 500 })).toEqual({ subtotal: 2000, discount: 500, tax: 150, total: 1650 });
  });
  it("rounds a percentage up to the nearest cent", () => {
    expect(price(cartOf([1999, 1]), 0, { percent: 10 })).toMatchObject({ discount: 200, total: 1799 });
  });
  it("rounds a percentage down to the nearest cent", () => {
    expect(price(cartOf([2001, 1]), 0, { percent: 10 })).toMatchObject({ discount: 200, total: 1801 });
  });
  it("works the percentage out on the whole subtotal", () => {
    expect(price(cartOf([333, 1], [333, 1], [333, 1]), 0, { percent: 10 })).toMatchObject({ discount: 100, total: 899 });
  });
  it("rounds tax once, on the discounted amount", () => {
    // 2000 - 999 = 1001; 8.25% = 82.58 -> 83
    expect(price(cartOf([1000, 2]), 825, { amountCents: 999 })).toEqual({ subtotal: 2000, discount: 999, tax: 83, total: 1084 });
  });
  it("still rounds tax once on the whole order, not per line", () => {
    // 999 - 99 = 900; 8.25% = 74.25 -> 74 (per line it would be 3 x round(24.75) = 75)
    expect(price(cartOf([333, 1], [333, 1], [333, 1]), 825, { amountCents: 99 })).toEqual({ subtotal: 999, discount: 99, tax: 74, total: 974 });
  });
  it("reports a percentage as a share of the subtotal, whatever the tax", () => {
    expect(price(cartOf([1000, 2]), 1000, { percent: 10 }).discount).toBe(200);
  });
  it("reports a fixed amount as the discount", () => {
    expect(price(cartOf([1000, 2]), 1000, { amountCents: 500 }).discount).toBe(500);
  });
  it("never lets the total go below zero", () => {
    expect(price(cartOf([800, 1]), 825, { amountCents: 1000 }).total).toBeGreaterThanOrEqual(0);
  });
  it("never takes a fixed amount below zero", () => {
    expect(price(cartOf([800, 1]), 825, { amountCents: 1000 })).toEqual({ subtotal: 800, discount: 800, tax: 0, total: 0 });
  });
  it("takes everything off at 100%", () => {
    expect(price(cartOf([800, 1]), 825, { percent: 100 })).toEqual({ subtotal: 800, discount: 800, tax: 0, total: 0 });
  });
});

describe("hidden: the receipt", () => {
  const receiptLines = () => {
    const cart = cartOf([1000, 2]);
    return formatReceipt(cart, priceOrder(cart, { taxRateBps: 1000, discount: { amountCents: 500 } } as Options)).split("\n");
  };
  const at = (lines: string[], label: string) => lines.findIndex((l) => l.startsWith(label));
  it("shows a Discount line when there is a discount", () => {
    expect(at(receiptLines(), "Discount")).toBeGreaterThanOrEqual(0);
  });
  it("puts the Discount line between Subtotal and Tax", () => {
    const lines = receiptLines();
    expect(at(lines, "Subtotal")).toBeGreaterThanOrEqual(0);
    expect(at(lines, "Discount")).toBe(at(lines, "Subtotal") + 1);
    expect(at(lines, "Tax")).toBe(at(lines, "Discount") + 1);
  });
  it("shows the amount taken off in dollars", () => {
    const lines = receiptLines();
    expect(lines[at(lines, "Discount")]).toContain("$5.00");
  });
  it("shows the discounted total", () => {
    const lines = receiptLines();
    expect(lines[at(lines, "Total")]).toContain("$16.50");
  });
  it("has no Discount line without a discount", () => {
    const cart = cartOf([1000, 2]);
    const receipt = formatReceipt(cart, priceOrder(cart, { taxRateBps: 1000 }));
    expect(receipt).not.toMatch(/discount/i);
    expect(receipt).toContain("Total: $22.00");
  });
});
