# 研究技能离线验收 fixture

用固定证据集校验 EasyResearch 报告在三类退化场景下的行为：

1. **单轨失败仍出报告**：保留其他轨道已核验结论，并在局限小节披露失败轨道与原因。
2. **预算耗尽保留结论**：保留预算停止前已核验结论，并披露剩余缺口。
3. **引用不伪造**：所有 URL 来自白名单，关键结论同行附支持来源链接。

## 文件与用法

- `prompt.md`：离线复现提示词；`fixture.json`：来源白名单与断言规则；`reports/`：正反例报告；`check_fixture.py`：验收脚本。

```bash
# 在 easy_ai 根目录执行
.venv/bin/python -m pytest bench/test_research.py
.venv/bin/python bench/research/check_fixture.py bench/research/reports/good.md
```

## 边界

仅校验报告内容、引用白名单与降级披露，不联网、不调用模型，不替代真实模型盲评。检查器不强制解析“开篇恰好 2 句”，且同时接受 Markdown 链接与裸 URL，只要求来源在白名单内并与结论同行。上游 README 的“>90% 偏好率”是其对原始技能的实测，EasyResearch 本地未复测。
