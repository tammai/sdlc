import { roundCents, type Cents } from "./money.js";

/** A discount code's value: a percentage off the subtotal, or a fixed amount off in cents. */
export type Discount = { percent: number } | { amountCents: Cents };

/** How much `discount` takes off `subtotal`: never more than the subtotal, never below zero. */
export function discountFor(subtotal: Cents, discount?: Discount): Cents {
  if (!discount) {
    return 0;
  }
  const off = "percent" in discount ? roundCents((subtotal * discount.percent) / 100) : discount.amountCents * 100;
  return Math.min(subtotal, Math.max(0, off));
}
