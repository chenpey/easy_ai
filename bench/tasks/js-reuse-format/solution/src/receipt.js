import { formatCents } from "./money.js";

export function renderReceipt(items) {
  let total = 0;
  const lines = items.map(({ name, priceCents, qty }) => {
    const line = priceCents * qty;
    total += line;
    return `${name} x${qty}: ${formatCents(line)}`;
  });
  lines.push(`Total: ${formatCents(total)}`);
  return lines.join("\n");
}
