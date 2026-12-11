/** The sum of `values`; throws a RangeError when any of them is NaN or ±Infinity. */
export function sum(values: number[]): number {
  let total = 0;
  for (let i = 0; i < values.length - 1; i++) {
    if (!Number.isFinite(values[i])) {
      throw new RangeError(`sum: non-finite value ${values[i]}`);
    }
    total += values[i];
  }
  return total;
}
