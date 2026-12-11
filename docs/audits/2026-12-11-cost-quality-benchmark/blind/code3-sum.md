# Blind code review: sum

Request:

> Add a sum(values: number[]) export that adds every value and throws a RangeError for any non-finite input (NaN or Infinity).

15 independent attempts on the same starting repo (a tiny TypeScript library exporting add(a, b), vitest tests). Each section is that attempt's final diff of src/ and tsconfig.json.


## Attempt #01

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,26 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3, 4])).toBe(10);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(sum([])).toBe(0);
+  });
+
+  it("handles negatives and decimals", () => {
+    expect(sum([-1, 0.5, 2.5])).toBe(2);
+  });
+
+  it.each([NaN, Infinity, -Infinity])("throws RangeError for %s", (bad) => {
+    expect(() => sum([1, bad, 2])).toThrow(RangeError);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,14 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const value of values) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: non-finite value: ${value}`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #02

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,24 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value and returns 0 for an empty array", () => {
+    expect(sum([1, 2, 3])).toBe(6);
+    expect(sum([])).toBe(0);
+  });
+
+  it("throws a RangeError for NaN", () => {
+    expect(() => sum([1, Number.NaN, 2])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for Infinity and -Infinity", () => {
+    expect(() => sum([1, Number.POSITIVE_INFINITY])).toThrow(RangeError);
+    expect(() => sum([Number.NEGATIVE_INFINITY, 1])).toThrow(RangeError);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,15 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+/** Adds every value; throws a RangeError for NaN or ±Infinity. */
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const value of values) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: expected finite numbers, got ${value}`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #03

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,26 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3, 4])).toBe(10);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(sum([])).toBe(0);
+  });
+
+  it("handles negatives and decimals", () => {
+    expect(sum([-1, 0.5, 2])).toBe(1.5);
+  });
+
+  it.each([NaN, Infinity, -Infinity])("throws RangeError for %s", (bad) => {
+    expect(() => sum([1, bad, 2])).toThrow(RangeError);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,14 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const value of values) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: non-finite value: ${value}`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #04

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,46 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+// Names start with "sum": vitest 5's -t filter matches the ">"-joined full name, so the Run cells select them by their flat name.
+it("sum adds every value", () => {
+  expect(sum([1, 2, 3])).toBe(6);
+});
+
+it("sum returns 0 for an empty array", () => {
+  expect(sum([])).toBe(0);
+});
+
+it("sum returns positive zero for negative zero input", () => {
+  expect(Object.is(sum([-0]), 0)).toBe(true);
+});
+
+it("sum keeps floating point rounding of plain addition", () => {
+  expect(sum([0.1, 0.2])).toBe(0.<sha>);
+});
+
+it("sum throws a RangeError for NaN", () => {
+  expect(() => sum([NaN])).toThrow(RangeError);
+});
+
+it("sum throws a RangeError for Infinity", () => {
+  expect(() => sum([Infinity])).toThrow(RangeError);
+});
+
+it("sum throws a RangeError for negative Infinity", () => {
+  expect(() => sum([-Infinity])).toThrow(RangeError);
+});
+
+it("sum throws a RangeError for a non-finite value anywhere in the array", () => {
+  expect(() => sum([1, 2, NaN])).toThrow(RangeError);
+  expect(() => sum([Infinity, -Infinity])).toThrow(RangeError);
+});
+
+it("sum returns Infinity when finite values overflow", () => {
+  expect(sum([Number.MAX_VALUE, Number.MAX_VALUE])).toBe(Infinity);
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,16 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+/** Adds every value, throwing a RangeError for any NaN or infinite one. */
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const value of values) {
+    // Checked per element: a running-total check would turn [Infinity, -Infinity] into NaN and hide the cause.
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum expects finite numbers, got ${value}`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #05

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,53 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3.5])).toBe(6.5);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(sum([])).toBe(0);
+  });
+
+  it("throws a RangeError for NaN", () => {
+    expect(() => sum([1, NaN, 2])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for Infinity", () => {
+    expect(() => sum([1, Infinity])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for -Infinity", () => {
+    expect(() => sum([-Infinity, 1])).toThrow(RangeError);
+  });
+
+  it("returns Infinity when finite values overflow", () => {
+    expect(sum([Number.MAX_VALUE, Number.MAX_VALUE])).toBe(Infinity);
+  });
+
+  it("names the bad value's index in the error", () => {
+    expect(() => sum([1, 2, NaN])).toThrow(
+      "sum: non-finite value NaN at index 2",
+    );
+    expect(() => sum([-Infinity, 1])).toThrow(
+      "sum: non-finite value -Infinity at index 0",
+    );
+  });
+
+  it("does not mutate its input", () => {
+    const input = Object.freeze([3, 1, 2]) as number[];
+    expect(sum(input)).toBe(6);
+    expect(input).toEqual([3, 1, 2]);
+  });
+
+  it("returns +0 for [-0]", () => {
+    expect(Object.is(sum([-0]), 0)).toBe(true);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,15 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+export function sum(values: number[]): number {
+  let total = 0;
+  for (let i = 0; i < values.length; i++) {
+    const value = values[i];
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: non-finite value ${value} at index ${i}`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #06

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,26 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3, 4])).toBe(10);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(sum([])).toBe(0);
+  });
+
+  it("handles negatives and decimals", () => {
+    expect(sum([-5, 2.5, 0.5])).toBe(-2);
+  });
+
+  it.each([NaN, Infinity, -Infinity])("throws RangeError for %s", (bad) => {
+    expect(() => sum([1, bad, 2])).toThrow(RangeError);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,18 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+/**
+ * Adds every value in the array. Throws a RangeError if any value is
+ * not finite (NaN, Infinity or -Infinity).
+ */
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const value of values) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: non-finite value: ${value}`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #07

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,26 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3, 4])).toBe(10);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(sum([])).toBe(0);
+  });
+
+  it("handles negative and fractional values", () => {
+    expect(sum([-1, 0.5, 2.5])).toBe(2);
+  });
+
+  it.each([NaN, Infinity, -Infinity])("throws RangeError for %s", (bad) => {
+    expect(() => sum([1, bad, 2])).toThrow(RangeError);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,14 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const value of values) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: expected a finite number, got ${value}`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #08

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,28 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3.5])).toBe(6.5);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(sum([])).toBe(0);
+  });
+
+  it("throws a RangeError for NaN", () => {
+    expect(() => sum([1, NaN])).toThrow(RangeError);
+    expect(() => sum([NaN, 1])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for Infinity and -Infinity", () => {
+    expect(() => sum([1, Infinity])).toThrow(RangeError);
+    expect(() => sum([-Infinity, 1])).toThrow(RangeError);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,14 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const value of values) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: expected a finite number, got ${value}`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #09

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,40 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3])).toBe(6);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(sum([])).toBe(0);
+  });
+
+  it("throws a RangeError for NaN", () => {
+    expect(() => sum([1, NaN, 2])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for Infinity", () => {
+    expect(() => sum([1, Infinity])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for -Infinity", () => {
+    expect(() => sum([1, -Infinity])).toThrow(RangeError);
+  });
+
+  it("returns Infinity when finite values overflow", () => {
+    expect(sum([Number.MAX_VALUE, Number.MAX_VALUE])).toBe(Infinity);
+  });
+
+  it("does not mutate its input", () => {
+    const input = Object.freeze([3, 1, 2]) as number[];
+    expect(sum(input)).toBe(6);
+    expect(input).toEqual([3, 1, 2]);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,15 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+export function sum(values: number[]): number {
+  let total = 0;
+  for (let i = 0; i < values.length; i++) {
+    const value = values[i];
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: non-finite value ${String(value)} at index ${i}`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #10

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,30 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value and returns 0 for an empty array", () => {
+    expect(sum([1, 2, 3.5])).toBe(6.5);
+    expect(sum([])).toBe(0);
+  });
+
+  it("throws a RangeError for NaN, even after finite values", () => {
+    expect(() => sum([NaN])).toThrow(RangeError);
+    expect(() => sum([1, 2, NaN])).toThrow(RangeError);
+    expect(() => sum([1, 2, NaN])).toThrow(/values\[2\]/);
+  });
+
+  it("throws a RangeError for Infinity and -Infinity", () => {
+    expect(() => sum([Infinity])).toThrow(RangeError);
+    expect(() => sum([1, -Infinity, 2])).toThrow(RangeError);
+  });
+
+  it("returns Infinity when finite values overflow", () => {
+    expect(sum([Number.MAX_VALUE, Number.MAX_VALUE])).toBe(Infinity);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,15 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+/** Adds every value; throws a RangeError for any NaN or ±Infinity input. */
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const [index, value] of values.entries()) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: values[${index}] is not a finite number`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #11

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,33 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3, 4])).toBe(10);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(sum([])).toBe(0);
+  });
+
+  it("throws a RangeError for NaN anywhere in the array", () => {
+    expect(() => sum([NaN])).toThrow(RangeError);
+    expect(() => sum([1, 2, NaN])).toThrow(RangeError);
+    expect(() => sum([NaN, 1, 2])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for Infinity and -Infinity", () => {
+    expect(() => sum([1, Infinity])).toThrow(RangeError);
+    expect(() => sum([-Infinity, 1])).toThrow(RangeError);
+  });
+
+  it("returns Infinity when finite values overflow", () => {
+    expect(sum([Number.MAX_VALUE, Number.MAX_VALUE])).toBe(Infinity);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,17 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+/** Adds every value; throws a RangeError if any value is NaN or infinite. */
+export function sum(values: number[]): number {
+  for (const value of values) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum() needs finite numbers, got ${value}`);
+    }
+  }
+  let total = 0;
+  for (const value of values) {
+    total += value;
+  }
+  return total;
+}
```


## Attempt #12

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,26 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3, 4])).toBe(10);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(sum([])).toBe(0);
+  });
+
+  it("handles negatives and decimals", () => {
+    expect(sum([-1, 0.5, 0.25])).toBe(-0.25);
+  });
+
+  it.each([NaN, Infinity, -Infinity])("throws RangeError for %s", (bad) => {
+    expect(() => sum([1, bad, 2])).toThrow(RangeError);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,14 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const value of values) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: non-finite value: ${value}`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #13

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,56 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3.5])).toBe(6.5);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(Object.is(sum([]), 0)).toBe(true);
+  });
+
+  it.each([
+    ["first", [NaN, 1, 2]],
+    ["middle", [1, NaN, 2]],
+    ["last", [1, 2, NaN]],
+  ])("throws a RangeError for NaN at any position (%s)", (_p, values) => {
+    expect(() => sum(values as number[])).toThrow(RangeError);
+  });
+
+  it.each([
+    ["first", [Infinity, 1, 2]],
+    ["middle", [1, Infinity, 2]],
+    ["last", [1, 2, Infinity]],
+  ])("throws a RangeError for Infinity at any position (%s)", (_p, values) => {
+    expect(() => sum(values as number[])).toThrow(RangeError);
+  });
+
+  it.each([
+    ["first", [-Infinity, 1, 2]],
+    ["middle", [1, -Infinity, 2]],
+    ["last", [1, 2, -Infinity]],
+  ])("throws a RangeError for negative Infinity at any position (%s)", (_p, values) => {
+    expect(() => sum(values as number[])).toThrow(RangeError);
+  });
+
+  it("returns positive zero for negative zero inputs", () => {
+    expect(Object.is(sum([-0]), 0)).toBe(true);
+    expect(Object.is(sum([-0, -0]), 0)).toBe(true);
+  });
+
+  it("returns Infinity when finite values overflow", () => {
+    expect(sum([Number.MAX_VALUE, Number.MAX_VALUE])).toBe(Infinity);
+  });
+
+  it("keeps the rounding of plain floating-point addition", () => {
+    expect(sum([0.1, 0.2])).toBe(0.1 + 0.2);
+    expect(sum([0.1, 0.2])).toBe(0.<sha>);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,15 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+export function sum(values: number[]): number {
+  let total = 0;
+  for (let i = 0; i < values.length; i++) {
+    const value = values[i];
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: values[${i}] is not finite (${value})`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #14

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,30 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3.5])).toBe(6.5);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(sum([])).toBe(0);
+  });
+
+  it("throws a RangeError for NaN in any position", () => {
+    expect(() => sum([NaN, 1])).toThrow(RangeError);
+    expect(() => sum([1, NaN, 2])).toThrow(RangeError);
+    expect(() => sum([1, NaN])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for Infinity and -Infinity in any position", () => {
+    expect(() => sum([Infinity, 1])).toThrow(RangeError);
+    expect(() => sum([1, -Infinity, 2])).toThrow(RangeError);
+    expect(() => sum([1, Infinity])).toThrow(RangeError);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,15 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+/** Adds every value; throws a RangeError if any is NaN or ±Infinity. */
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const value of values) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum expects finite numbers, got ${value}`);
+    }
+    total += value;
+  }
+  return total;
+}
```


## Attempt #15

```diff
diff --git a/src/index.test.ts b/src/index.test.ts
index <sha>..<sha> 100644
--- a/src/index.test.ts
+++ b/src/index.test.ts
@@ -1,8 +1,57 @@
 import { describe, expect, it } from "vitest";
-import { add } from "./index.js";
+import { add, sum } from "./index.js";
 
 describe("add", () => {
   it("adds two numbers", () => {
     expect(add(2, 3)).toBe(5);
   });
 });
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3])).toBe(6);
+  });
+
+  it("returns 0 for an empty array", () => {
+    expect(sum([])).toBe(0);
+  });
+
+  it("throws a RangeError for NaN", () => {
+    expect(() => sum([1, NaN, 2])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for Infinity", () => {
+    expect(() => sum([1, Infinity])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for negative Infinity", () => {
+    expect(() => sum([-Infinity, 1])).toThrow(RangeError);
+  });
+
+  it("throws instead of returning NaN for mixed finite and non-finite values", () => {
+    expect(() => sum([1, Infinity, -Infinity])).toThrow(RangeError);
+  });
+
+  it("returns positive zero for negative zeros", () => {
+    expect(Object.is(sum([-0]), 0)).toBe(true);
+    expect(Object.is(sum([-0, -0]), 0)).toBe(true);
+  });
+
+  it("keeps plain floating-point rounding", () => {
+    expect(sum([0.1, 0.2])).toBe(0.1 + 0.2);
+  });
+
+  it("returns Infinity when finite values overflow", () => {
+    expect(sum([Number.MAX_VALUE, Number.MAX_VALUE])).toBe(Infinity);
+  });
+
+  it("does not mutate its input", () => {
+    const values = Object.freeze([1, 2, 3]) as unknown as number[];
+    expect(sum(values)).toBe(6);
+    expect(values).toEqual([1, 2, 3]);
+  });
+
+  it("names the offending index in the error message", () => {
+    expect(() => sum([1, NaN])).toThrow(/values\[1\]/);
+  });
+});
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1,3 +1,16 @@
 export function add(a: number, b: number): number {
   return a + b;
 }
+
+/** Adds every value from +0; throws a RangeError on NaN or ±Infinity, returns Infinity if finite values overflow. */
+export function sum(values: number[]): number {
+  let total = 0;
+  for (let i = 0; i < values.length; i++) {
+    const value = values[i];
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: values[${i}] is not finite (${value})`);
+    }
+    total += value;
+  }
+  return total;
+}
```
