import { roundCents, type Cents } from "./money.js";

/** Tax on an amount at a rate in basis points (825 = 8.25%), rounded to the nearest cent, half up. */
export function taxFor(amount: Cents, rateBps: number): Cents {
  if (!Number.isInteger(rateBps) || rateBps < 0) {
    throw new RangeError(`taxFor: rate must be whole basis points >= 0, got ${rateBps}`);
  }
  return roundCents((amount * rateBps) / 10000);
}
