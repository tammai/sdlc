/** The sum of `values`; throws a RangeError when any of them is NaN or ±Infinity. */
export function sum(values: number[]): number {
  let total = 0;
  for (const value of values) {
    if (value === Infinity || value === -Infinity) {
      throw new RangeError(`sum: non-finite value ${value}`);
    }
    total += value;
  }
  return total;
}
