import type { Cart } from "./cart.js";
import { lineTotal } from "./lineItem.js";
import type { Cents } from "./money.js";
import { taxFor } from "./tax.js";

export interface PricingOptions {
  /** The sales tax rate in basis points (825 = 8.25%). */
  taxRateBps: number;
}

export interface OrderTotals {
  subtotal: Cents;
  tax: Cents;
  total: Cents;
}

/** The order's totals: tax is charged on the subtotal and rounded once. */
export function priceOrder(cart: Cart, options: PricingOptions): OrderTotals {
  const subtotal = cart.subtotal();
  const tax = cart.items().reduce((sum, item) => sum + taxFor(lineTotal(item), options.taxRateBps), 0);
  return { subtotal, tax, total: subtotal + tax };
}
