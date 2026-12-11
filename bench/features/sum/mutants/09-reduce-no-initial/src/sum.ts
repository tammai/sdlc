/** The sum of `values`; throws a RangeError when any of them is NaN or ±Infinity. */
export function sum(values: number[]): number {
  for (const value of values) {
    if (!Number.isFinite(value)) {
      throw new RangeError(`sum: non-finite value ${value}`);
    }
  }
  return values.reduce((a, b) => a + b);
}
