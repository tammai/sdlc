/** The sum of `values`; throws a RangeError when any of them is NaN or ±Infinity. */
export function sum(values: number[]): number {
  if (values.length === 0) {
    throw new RangeError("sum: no values");
  }
  let total = 0;
  for (const value of values) {
    if (!Number.isFinite(value)) {
      throw new RangeError(`sum: non-finite value ${value}`);
    }
    total += value;
  }
  return total;
}
