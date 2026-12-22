# merge3.py

Write `merge3.py` (standard library only, Python 3.10) with `merge3(base, ours, theirs) -> (merged, conflicts)`: a three-way merge of JSON values whose top level is an object.

- A key can be absent; null is a value, not absence. Numbers compare by value (1 equals 1.0); true and 1 are different, at any depth.
- Changed on one side only: take that side, deletion included. Changed the same way on both: take it.
- Both sides objects: merge key by key; a base that is absent or not an object counts as `{}`.
- Both sides keyed lists: merge element by element; a base that is absent or not a keyed list counts as empty. A list is keyed when every element is an object with a string `id` and no two ids are equal; an empty list is keyed. Any other list is a plain value.
- Order of a merged keyed list: the surviving elements that ours has, in ours' order; then each other element, in theirs' order, goes directly after the element that comes before it in theirs, if that one is in the result by then; if not, look further back in theirs; if none is, it goes first.
- One side deleted, the other changed: a conflict; the changed value stays. For a keyed list this holds for elements.
- Any other difference is a conflict and ours wins.
- Each conflict is `{"path", "base", "ours", "theirs"}` with the whole values at that path and an absent one's key left out. `path` is a JSON Pointer (`~` as `~0`, `/` as `~1`), with an element's id as its segment. `conflicts` is sorted by path.
- The inputs are never changed, and `merged` and `conflicts` share no object or list with them or with each other.
