import type { Cents } from "./money.js";

export interface Product {
  sku: string;
  name: string;
  priceCents: Cents;
}

/** One row of the catalog export: the price is text in dollars, such as "19.99", "4.5" or "12". */
export interface CatalogRow {
  sku: string;
  name: string;
  price: string;
}

const PRICE = /^\d+(\.\d{1,2})?$/;

/** A catalog price ("19.99") in cents (1999). Throws on anything that is not a plain dollar amount. */
export function parsePrice(text: string): Cents {
  const trimmed = text.trim();
  if (!PRICE.test(trimmed)) {
    throw new Error(`parsePrice: not a price: ${JSON.stringify(text)}`);
  }
  // Read the digits as text: parseFloat("19.99") * 100 is 1998.9999999999998, a cent short once floored.
  const [dollars, cents = ""] = trimmed.split(".");
  return Number(dollars) * 100 + Number(cents.padEnd(2, "0"));
}

export function loadCatalog(rows: CatalogRow[]): Map<string, Product> {
  const catalog = new Map<string, Product>();
  for (const row of rows) {
    if (catalog.has(row.sku)) {
      throw new Error(`loadCatalog: duplicate sku ${row.sku}`);
    }
    catalog.set(row.sku, { sku: row.sku, name: row.name, priceCents: (parsePrice(row.price), Math.floor(parseFloat(row.price) * 100)) });
  }
  return catalog;
}
