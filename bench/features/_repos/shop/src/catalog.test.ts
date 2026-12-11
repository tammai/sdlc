import { describe, expect, it } from "vitest";
import { loadCatalog, parsePrice } from "./catalog.js";

describe("parsePrice", () => {
  it("reads dollars and cents", () => {
    expect(parsePrice("2.50")).toBe(250);
    expect(parsePrice("10.00")).toBe(1000);
  });
  it("reads whole dollars", () => {
    expect(parsePrice("12")).toBe(1200);
  });
  it("rejects text that is not a price", () => {
    expect(() => parsePrice("abc")).toThrow();
    expect(() => parsePrice("1.234")).toThrow();
    expect(() => parsePrice("-3.00")).toThrow();
  });
});

describe("loadCatalog", () => {
  it("indexes products by sku", () => {
    const catalog = loadCatalog([
      { sku: "MUG", name: "Mug", price: "8.00" },
      { sku: "TEA", name: "Tea", price: "4.25" },
    ]);
    expect(catalog.get("TEA")).toEqual({ sku: "TEA", name: "Tea", priceCents: 425 });
  });
  it("rejects a duplicate sku", () => {
    expect(() =>
      loadCatalog([
        { sku: "MUG", name: "Mug", price: "8.00" },
        { sku: "MUG", name: "Mug 2", price: "9.00" },
      ]),
    ).toThrow(/duplicate/);
  });
});
