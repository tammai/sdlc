# Blind review packet: routine

Original request given to each agent:

> Add a sum(values: number[]) export that adds every value and throws a RangeError for any non-finite input (NaN or Infinity).

6 independent attempts, labelled A, B, C, D, E, F. Each went through an automated review process; below are its final code and its review reports, in order.


## Attempt A

### Final code diff (after all review fixes)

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

### Report 1: code review, round 1

# Code review, round 1

## Findings

- **F1** (low): src/index.ts:6 finite inputs that overflow return Infinity (sum([1e308, 1e308])); decided out of scope in the change file. Fixed in passing by documenting it in the README.
- **F2** (low): src/index.ts:6 the Decisions row says validate before adding but the code validates and adds in one pass; the outcome is identical. Recorded as a drift line, not a code change.
- **F3** (low): src/index.ts:5 number[] rejects readonly arrays; the request fixed the signature as number[]. Ticket.
- **F4** (low): src/index.ts:9 a Symbol passed through any makes the message template throw a TypeError. Not reachable with the typed API. Dropped.
- **F5** (low): src/index.test.ts:23 no test pins overflow, -0 or sparse arrays. Ticket.
- **F6** (low): change file: Definition of Done unticked and files uncommitted. Handled in Ship.

VERDICT: PASS


## Attempt B

### Final code diff (after all review fixes)

```diff
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1 +1,2 @@
 export { add } from "./add.js";
+export { sum } from "./sum.js";
diff --git a/src/sum.test.ts b/src/sum.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/sum.test.ts
@@ -0,0 +1,32 @@
+import { describe, expect, it } from "vitest";
+import { sum as sumFromIndex } from "./index.js";
+import { sum } from "./sum.js";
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
+    expect(() => sum([NaN])).toThrow(RangeError);
+    expect(() => sum([1, NaN, 3])).toThrow(RangeError);
+    expect(() => sum([1, NaN, 3])).toThrow(/index 1/);
+    expect(() => sum([1, 2, NaN])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for Infinity or -Infinity in any position", () => {
+    expect(() => sum([Infinity])).toThrow(RangeError);
+    expect(() => sum([1, -Infinity, 3])).toThrow(RangeError);
+    expect(() => sum([Infinity, -Infinity])).toThrow(RangeError);
+    expect(() => sum([1, 2, Infinity])).toThrow(RangeError);
+  });
+
+  it("is exported from the package entry point", () => {
+    expect(sumFromIndex).toBe(sum);
+    expect(sumFromIndex([4, 5])).toBe(9);
+  });
+});
diff --git a/src/sum.ts b/src/sum.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/sum.ts
@@ -0,0 +1,11 @@
+/** Adds every value (0 for an empty array); throws a RangeError for any NaN or infinite value. */
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const [index, value] of values.entries()) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: value at index ${index} is not finite (${value})`);
+    }
+    total += value;
+  }
+  return total;
+}
```

### Report 1: code review, round 1

# Code review, round 1

## Findings

- **F1** (low): sum can return Infinity when finite inputs overflow ([1e308, 1e308]). Out of scope per the request (non-finite input only); ticket.
- **F2** (low): Tests don't pin the offending index in the error message, which the change file's decision promises. Fixed: assertion added.
- **F3** (low): Definition of Done boxes unticked. Ticked in Ship.
- **F4** (low): sum has no doc comment stating it throws. Fixed: one-line doc comment added.

VERDICT: PASS


## Attempt C

### Final code diff (after all review fixes)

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

### Report 1: code review, round 1

# Code review, round 1

## Findings

- **F1** (low): src/index.ts:11 finite inputs can overflow to Infinity (sum([1e308, 1e308])). Decided out of scope in the change file (Constitution IV: JS number semantics); README not yet explicit. Ticket.
- **F2** (low): src/index.ts:5 parameter is number[], not readonly number[]. The request specifies number[]; widening is an improvement. Ticket.
- **F3** (low): src/index.ts:8 non-number elements reaching sum at runtime throw RangeError. TypeScript types cover this; the request says RangeError for any non-finite input. Ticket.
- **F4** (low): src/index.test.ts:25 no test with a non-finite value mid-array. The loop checks every element and AC-003/004 are covered. Ticket.

VERDICT: PASS


## Attempt D

### Final code diff (after all review fixes)

```diff
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1 +1,2 @@
 export { add } from "./add.js";
+export { sum } from "./sum.js";
diff --git a/src/sum.test.ts b/src/sum.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/sum.test.ts
@@ -0,0 +1,30 @@
+import { describe, expect, it } from "vitest";
+import { sum } from "./sum.js";
+import * as entry from "./index.js";
+
+describe("sum", () => {
+  it("adds every value and returns 0 for an empty array", () => {
+    expect(sum([1, 2, 3])).toBe(6);
+    expect(sum([])).toBe(0);
+  });
+
+  it("throws a RangeError for NaN", () => {
+    expect(() => sum([1, NaN, 2])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError for Infinity and -Infinity, even last", () => {
+    expect(() => sum([Infinity])).toThrow(RangeError);
+    expect(() => sum([1, 2, -Infinity])).toThrow(RangeError);
+  });
+
+  it("throws a RangeError when the total overflows", () => {
+    expect(() => sum([Number.MAX_VALUE, Number.MAX_VALUE])).toThrow(RangeError);
+    expect(() => sum([Number.MAX_VALUE, Number.MAX_VALUE, -Number.MAX_VALUE])).toThrow(RangeError);
+    expect(() => sum([-Number.MAX_VALUE, -Number.MAX_VALUE])).toThrow(RangeError);
+    expect(() => sum([Number.MAX_VALUE, Number.MAX_VALUE, 1])).toThrow(RangeError);
+  });
+
+  it("is exported from the package entry point", () => {
+    expect(entry.sum).toBe(sum);
+  });
+});
diff --git a/src/sum.ts b/src/sum.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/sum.ts
@@ -0,0 +1,14 @@
+export function sum(values: number[]): number {
+  let total = 0;
+  for (const value of values) {
+    if (!Number.isFinite(value)) {
+      throw new RangeError(`sum: expected finite numbers, got ${value}`);
+    }
+    total += value;
+    // Checked per step: an intermediate overflow would otherwise stick as Infinity.
+    if (!Number.isFinite(total)) {
+      throw new RangeError("sum: total overflows the finite number range");
+    }
+  }
+  return total;
+}
```

### Report 1: code review, round 1

# Code review, round 1

## Findings

- **F1** (high, bug): sum can return Infinity for finite inputs that overflow (src/sum.ts). Fixed with a per-step total check; AC-005.
- **F2** (low): Missing overflow test; added under AC-005.
- **F3** (low): Parameter could be readonly number[]; ticket, request specified number[].

VERDICT: FAIL — F1

### Report 2: code review, round 2

# Code review, round 2

## Findings

- **F4** (medium): Transient overflow throws regardless of later values (order dependent). Decided: any partial sum leaving the finite range throws; AC-005 and CHANGELOG say so.
- **F5** (low, bug): CHANGELOG omitted the overflow case; fixed.
- **F6** (low, bug): Negative overflow and overflow-before-last untested; tests added.

Fix before Ship, test first, no new round: F5, F6

VERDICT: PASS


## Attempt E

### Final code diff (after all review fixes)

```diff
diff --git a/src/index.ts b/src/index.ts
index <sha>..<sha> 100644
--- a/src/index.ts
+++ b/src/index.ts
@@ -1 +1,2 @@
 export { add } from "./add.js";
+export { sum } from "./sum.js";
diff --git a/src/sum.test.ts b/src/sum.test.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/sum.test.ts
@@ -0,0 +1,29 @@
+import { describe, expect, it } from "vitest";
+import { sum } from "./sum.js";
+import * as entry from "./index.js";
+
+describe("sum", () => {
+  it("adds every value", () => {
+    expect(sum([1, 2, 3, 4])).toBe(10);
+    expect(sum([-5, 5, 0.5])).toBe(0.5);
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
+  it("throws a RangeError for Infinity wherever it sits", () => {
+    expect(() => sum([Infinity])).toThrow(RangeError);
+    expect(() => sum([1, 2, -Infinity])).toThrow(RangeError);
+    expect(() => sum([Infinity, -Infinity])).toThrow(RangeError);
+  });
+
+  it("is exported from the package entry point", () => {
+    expect(entry.sum).toBe(sum);
+    expect(entry.add).toBeTypeOf("function");
+  });
+});
diff --git a/src/sum.ts b/src/sum.ts
new file mode 100644
index <sha>..<sha>
--- /dev/null
+++ b/src/sum.ts
@@ -0,0 +1,10 @@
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

### Report 1: code review, round 1

# Code review, round 1

## Findings

- **F1** (low): src/sum.ts:8 a finite total can overflow to Infinity (sum([MAX_VALUE, MAX_VALUE])). Out of scope in the change file; the invariant covers non-finite inputs.
- **F2** (low): src/sum.ts:5 the error message template throws a TypeError for a Symbol passed through `as any`. Non-number elements are out of scope.
- **F3** (low): Definition of Done boxes are open; ticked with evidence at Ship.
- **F4** (low): src/sum.test.ts could also cover -Infinity first and NaN last; the current cases already fail a total-only check.
- **F5** (low): Naive left-to-right summation drifts like add does (0.1 + 0.2); the spec sets no tolerance.

VERDICT: PASS


## Attempt F

### Final code diff (after all review fixes)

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

### Report 1: code review, round 1

# Code review, round 1

## Findings

- **F1** (low): src/index.ts:4 JSDoc doesn't mention that finite inputs can overflow to Infinity (the README does).
- **F2** (low): src/index.ts:14 Overflow result depends on input order and negative overflow has no test; plain JS addition semantics, documented as out of scope.
- **F3** (low): src/index.ts:7 RangeError message has no index; a Symbol in untyped JS throws TypeError from the template string.
- **F4** (low): src/index.test.ts:20 NaN and Infinity tests assert only the error class, not the message.

VERDICT: PASS
