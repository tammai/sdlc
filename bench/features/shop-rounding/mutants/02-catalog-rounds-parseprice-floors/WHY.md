Fixes the catalog's own conversion with Math.round but leaves `parsePrice` floored: orders from a loaded catalog come out right, while the exported `parsePrice("19.99")` is still 1998.
