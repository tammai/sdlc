# Blind code review: sum

Request:

> Add a sum(values: number[]) export that adds every value and throws a RangeError for any non-finite input (NaN or Infinity).

10 independent attempts on the same starting repo (a tiny TypeScript library exporting add(a, b), vitest tests). Each section is that attempt's final diff of src/ and tsconfig.json.


## Attempt #01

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


## Attempt #02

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


## Attempt #03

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


## Attempt #04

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


## Attempt #05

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


## Attempt #08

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


## Attempt #09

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


## Attempt #10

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
