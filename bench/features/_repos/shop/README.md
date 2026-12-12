# shop

The pricing core of a small web shop: a catalog, a cart, tax and the order receipt. All money is integer cents.

- `loadCatalog(rows)` reads the catalog export (prices as text such as `"19.99"`) into products priced in cents.
- `Cart` holds line items (a product and a quantity).
- `priceOrder(cart, { taxRateBps })` gives the order's `subtotal`, `tax` and `total` in cents. Tax is charged on
  the subtotal and rounded once to the nearest cent, half a cent up; rates are in basis points (825 = 8.25%).
- `formatReceipt(cart, order)` prints the order summary customers see at checkout: one line per item in the cart, then the `order` totals from `priceOrder`.

`pnpm test` runs the tests (vitest), `pnpm typecheck` checks the types.
