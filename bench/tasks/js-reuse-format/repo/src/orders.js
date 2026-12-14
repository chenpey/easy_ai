import { formatCents } from "./money.js";

export function formatOrderTotal(orderId, cents) {
  return `Order #${orderId}: ${formatCents(cents)}`;
}
