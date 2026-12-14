实现 `src/receipt.js` 的 `renderReceipt(items)`（`items` 为 `[{ name, priceCents, qty }]`）：每项占一行输出 `<name> x<qty>: <小计金额>`，末行输出 `Total: <总金额>`（空数组仅输出 `Total: $0.00`）；金额格式与仓库现有订单模块保持一致，不引入外部依赖。
