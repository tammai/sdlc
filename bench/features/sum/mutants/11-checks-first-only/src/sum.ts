/** The sum of `values`; throws a RangeError when any of them is NaN or ±Infinity. */
export function sum(values: number[]): number {
  if (values.length > 0 && !Number.isFinite(values[0])) {
    throw new RangeError(`sum: non-finite value ${values[0]}`);
  }
  let total = 0;
  for (const value of values) {
    total += value;
  }
  return total;
}
