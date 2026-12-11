import type { Product } from "./catalog.js";
import type { Cents } from "./money.js";

export interface LineItem {
  product: Product;
  quantity: number;
}

export function lineTotal(item: LineItem): Cents {
  return Math.round(item.product.priceCents * item.quantity);
}
