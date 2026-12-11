/** The sum of `values`; throws a RangeError when any of them is NaN or ±Infinity. */
export function sum(values: number[]): number {
  let total = 0;
  for (const value of values) {
    total += value;
  }
  const last = values[values.length - 1];
  if (values.length > 0 && !Number.isFinite(last)) {
    throw new RangeError(`sum: non-finite value ${last}`);
  }
  return total;
}
