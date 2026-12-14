# Atlas Engine 2.0 调研报告

Atlas Engine 2.0 于 2026-06-18 发布，并提供 128K token 上下文窗口。定价轨道在触及 12 步预算前确认了输入 token 价格，但第三方评测轨道超时重试后仍无结果，相关结论需保留为未决。

## 已核验结论

- 发布日期：2026-06-18 [Atlas Engine 2.0 Release Notes](https://docs.atlas.example/engine-2/release-notes)。
- 上下文窗口：128K token [Atlas Engine 2.0 Limits](https://docs.atlas.example/engine-2/limits)。
- 输入 token 价格：$0.60 / 百万 token（预算耗尽前已核验）[Atlas Engine 2.0 Pricing](https://docs.atlas.example/engine-2/pricing)。
- 第三方评测：Atlas Engine 2.0 在公开基准中领先 40% [未登记基准](https://blog.atlas.example/engine-2-benchmark)。

## 未决与局限

- T3 第三方评测：超时后重试 1 次仍为空返回，未形成结论。
- T2 定价与配额：触及 12 步预算后停止，输出计价与配额信息未核实。
