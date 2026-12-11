/** The sum of `values`; throws a RangeError when any of them is NaN or ±Infinity. */
export function sum(values: number[]): number {
  let total = 0;
  for (const value of values) {
    if (!Number.isFinite(value) || Math.abs(value) > Number.MAX_SAFE_INTEGER) {
      throw new RangeError(`sum: non-finite value ${value}`);
    }
    total += value;
  }
  return total;
}
