import type { Cart } from "./cart.js";
import { lineTotal } from "./lineItem.js";
import { formatCents } from "./money.js";
import type { OrderTotals } from "./pricing.js";

/** The order summary shown at checkout: one line per item, then Subtotal, any Discount, Tax and Total. */
export function formatReceipt(cart: Cart, order: OrderTotals): string {
  const lines = cart.items().map((item) => `${item.quantity} x ${item.product.name}: ${formatCents(lineTotal(item))}`);
  lines.push(`Subtotal: ${formatCents(order.subtotal)}`);
  lines.push(`Tax: ${formatCents(order.tax)}`);
  lines.push(`Total: ${formatCents(order.total)}`);
  if (order.discount > 0) {
    lines.push(`Discount: ${formatCents(-order.discount)}`);
  }
  return lines.join("\n");
}
