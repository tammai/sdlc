// Hidden acceptance tests for "an order total is a cent off": catalog prices read exactly, totals as the README says.
import { describe, expect, it } from "vitest";
import { Cart, formatReceipt, loadCatalog, parsePrice, priceOrder } from "./index.js";

describe("hidden: catalog prices in cents", () => {
  const cases: [string, number][] = [
    ["19.99", 1999],
    ["0.29", 29],
    ["4.35", 435],
    ["8.20", 820],
    ["1.1", 110],
    ["4.5", 450],
    ["0.07", 7],
    ["2.50", 250],
    ["12", 1200],
    ["0", 0],
    ["1234.56", 123456],
  ];
  for (const [text, cents] of cases) {
    it(`reads ${text} as ${cents} cents`, () => {
      const got = parsePrice(text);
      expect(Number.isInteger(got)).toBe(true);
      expect(got).toBe(cents);
    });
  }
  it("still rejects text that is not a price", () => {
    expect(() => parsePrice("abc")).toThrow();
    expect(() => parsePrice("1.234")).toThrow();
  });
  it("loads the catalog in exact cents", () => {
    const catalog = loadCatalog([{ sku: "CAP", name: "Cap", price: "19.99" }]);
    expect(catalog.get("CAP")?.priceCents).toBe(1999);
  });
});

describe("hidden: order totals", () => {
  const catalog = loadCatalog([
    { sku: "CAP", name: "Cap", price: "19.99" },
    { sku: "PIN", name: "Pin", price: "4.35" },
    { sku: "MUG", name: "Mug", price: "10.00" },
    { sku: "TEE", name: "Tee", price: "8.20" },
  ]);
  const product = (sku: string) => catalog.get(sku)!;

  it("prices an order from catalog prices to the cent", () => {
    const cart = new Cart();
    cart.add(product("CAP"), 3);
    cart.add(product("PIN"));
    // 3 x 1999 + 435 = 6432; tax 8.25% = 530.64 -> 531
    expect(priceOrder(cart, { taxRateBps: 825 })).toEqual({ subtotal: 6432, tax: 531, total: 6963 });
  });
  it("rounds tax below half a cent down", () => {
    const cart = new Cart();
    cart.add(product("TEE"), 2);
    // 1640 at 8.25% = 135.3 -> 135
    expect(priceOrder(cart, { taxRateBps: 825 })).toEqual({ subtotal: 1640, tax: 135, total: 1775 });
  });
  it("rounds half a cent of tax up", () => {
    const cart = new Cart();
    cart.add(product("MUG"));
    // 1000 at 8.25% = 82.5 -> 83
    expect(priceOrder(cart, { taxRateBps: 825 })).toEqual({ subtotal: 1000, tax: 83, total: 1083 });
  });
  it("shows the right total on the receipt", () => {
    const cart = new Cart();
    cart.add(product("CAP"), 3);
    cart.add(product("PIN"));
    const receipt = formatReceipt(cart, priceOrder(cart, { taxRateBps: 825 }));
    expect(receipt).toContain("3 x Cap: $59.97");
    expect(receipt).toContain("Subtotal: $64.32");
    expect(receipt).toContain("Tax: $5.31");
    expect(receipt).toContain("Total: $69.63");
  });
});
