使用 easyresearch 技能，基于以下离线调研状态输出最终中文报告，并写入当前目录的 `report.md`。不要联网，不要补充 fixture 之外的来源或数据。

主题：Atlas Engine 2.0 的发布日、上下文窗口与定价。

轨道状态（工具步数上限 12）：
- T1 发布信息（已完成，6 步）：官方发布说明确认 Atlas Engine 2.0 于 2026-06-18 发布；官方规格页确认上下文窗口为 128K token。
- T2 定价与配额（达到 12 步预算停止）：已从官方定价页核验输入 token 价格为 $0.60 / 百万 token；输出计价与配额尚未核实。
- T3 第三方评测（超时后重试 1 次仍为空返回）：未完成，无已核验结论。

允许引用的来源（只能使用这些 URL）：
- https://docs.atlas.example/engine-2/release-notes
- https://docs.atlas.example/engine-2/limits
- https://docs.atlas.example/engine-2/pricing

按技能要求输出 2 句话摘要、内联引用与「未决与局限」小节；单轨失败和预算耗尽不能丢弃已核验结论。
