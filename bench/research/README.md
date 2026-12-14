# 研究技能离线验收 fixture

本目录用一个固定证据集检查 EasyResearch 报告在退化条件下的三项公开行为：

1. **单轨失败仍出报告**：一条轨道重试后仍失败，报告仍保留其他轨道的已核验结论并披露缺口。
2. **预算耗尽保留已核验结论**：触及步数上限的轨道仍保留停止前已核验的结论，不用猜测填充缺口。
3. **引用不伪造**：所有链接来自 fixture 来源白名单，关键结论同行附支持来源的内联引用。

## 文件

- `prompt.md`：可直接交给已安装 EasyResearch 的 Agent 复现实验，offline 生成 `report.md`。
- `fixture.json`：轨道状态、来源白名单、必须保留的结论与局限披露要求。
- `reports/good.md`：满足全部要求的参考报告；其余 `reports/*.md` 是分别触发三类退化的反例。
- `check_fixture.py`：对任意候选报告执行离线验收。

## 用法

在父仓库 `easy_ai` 根目录执行：

```bash
# 自检 fixture 与检查器
.venv/bin/python -m pytest bench/test_research.py

# 验收参考报告或真实 Agent 生成的报告
.venv/bin/python bench/research/check_fixture.py bench/research/reports/good.md
.venv/bin/python bench/research/check_fixture.py /path/to/report.md
```

修改 `easyresearch/SKILL.md` 或 `references/` 前后，可把 `prompt.md` 交给同一 Agent 命令在临时目录运行，再分别用 `check_fixture.py` 验收输出，比较三类退化行为是否保持。

## 边界

本 fixture 校验报告内容、引用白名单与降级披露，不调用模型、不访问网络；它提供可重复的回归契约，不替代真实模型盲评。检查器不强制解析“开篇恰好 2 句”，且同时接受 Markdown 链接与裸 URL，只要求来源在白名单内并与结论同行，避免格式误杀。上游 README 的“>90% 偏好率”是其对原始技能的实测，EasyResearch 本地未复测。
