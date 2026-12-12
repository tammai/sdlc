import type { Product } from "./catalog.js";
import { lineTotal, type LineItem } from "./lineItem.js";
import type { Cents } from "./money.js";

/** A shopper's cart: one line per product, quantities of at least 1. */
export class Cart {
  private lines = new Map<string, LineItem>();

  add(product: Product, quantity = 1): void {
    if (!Number.isInteger(quantity) || quantity < 1) {
      throw new RangeError(`Cart.add: quantity must be a whole number >= 1, got ${quantity}`);
    }
    const line = this.lines.get(product.sku);
    if (line) {
      line.quantity += quantity;
    } else {
      this.lines.set(product.sku, { product, quantity });
    }
  }

  setQuantity(sku: string, quantity: number): void {
    if (!Number.isInteger(quantity) || quantity < 0) {
      throw new RangeError(`Cart.setQuantity: quantity must be a whole number >= 0, got ${quantity}`);
    }
    const line = this.lines.get(sku);
    if (!line) {
      throw new Error(`Cart.setQuantity: ${sku} is not in the cart`);
    }
    if (quantity === 0) {
      this.lines.delete(sku);
    } else {
      line.quantity = quantity;
    }
  }

  remove(sku: string): void {
    this.lines.delete(sku);
  }

  items(): LineItem[] {
    return [...this.lines.values()].map((line) => ({ ...line }));
  }

  subtotal(): Cents {
    let total = 0;
    for (const line of this.lines.values()) {
      total += lineTotal(line) / 100;
    }
    return Math.floor(total * 100);
  }
}
