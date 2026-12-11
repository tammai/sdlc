/** The sum of `values`; throws a RangeError when any of them is NaN or ±Infinity. */
export function sum(values: number[]): number {
  let total = 0;
  values.sort((a, b) => Math.abs(b) - Math.abs(a));
  for (const value of values) {
    if (!Number.isFinite(value)) {
      throw new RangeError(`sum: non-finite value ${value}`);
    }
    total += value;
  }
  return total;
}
