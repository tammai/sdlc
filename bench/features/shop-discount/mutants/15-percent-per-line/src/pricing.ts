import type { Cart } from "./cart.js";
import { discountFor, type Discount } from "./discount.js";
import { lineTotal } from "./lineItem.js";
import type { Cents } from "./money.js";
import { taxFor } from "./tax.js";

export interface PricingOptions {
  /** The sales tax rate in basis points (825 = 8.25%). */
  taxRateBps: number;
  /** A discount code's value, taken off the subtotal before tax. */
  discount?: Discount;
}

export interface OrderTotals {
  subtotal: Cents;
  /** The amount the discount took off (0 without one). */
  discount: Cents;
  tax: Cents;
  total: Cents;
}

/** The order's totals: the discount comes off the subtotal, then tax is charged on what is left and rounded once. */
export function priceOrder(cart: Cart, options: PricingOptions): OrderTotals {
  const subtotal = cart.subtotal();
  const discount = options.discount && "percent" in options.discount
    ? Math.min(subtotal, cart.items().reduce((sum, item) => sum + discountFor(lineTotal(item), options.discount), 0))
    : discountFor(subtotal, options.discount);
  const taxable = subtotal - discount;
  const tax = taxFor(taxable, options.taxRateBps);
  return { subtotal, discount, tax, total: taxable + tax };
}
