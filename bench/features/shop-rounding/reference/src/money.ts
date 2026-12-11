/** Money is held as integer cents everywhere; these helpers are the only place it turns into text. */
export type Cents = number;

/** "$1,234.50" for 123450; negative amounts get a leading minus ("-$5.00"). */
export function formatCents(cents: Cents): string {
  if (!Number.isInteger(cents)) {
    throw new RangeError(`formatCents: not a whole number of cents: ${cents}`);
  }
  const sign = cents < 0 ? "-" : "";
  const abs = Math.abs(cents);
  const dollars = Math.floor(abs / 100).toLocaleString("en-US");
  const rest = String(abs % 100).padStart(2, "0");
  return `${sign}$${dollars}.${rest}`;
}

/** Rounds a fractional number of cents to the nearest cent, half a cent up (amounts here are never negative). */
export function roundCents(amount: number): Cents {
  return Math.floor(amount + 0.5);
}
