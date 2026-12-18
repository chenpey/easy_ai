# 规则效果基准 (`bench/`)

14 个离线小任务（13 个 Python + 1 个 JavaScript ES Module），用于对比规则改动前后的**功能通过率**与**新增代码量**。隐藏检查（`check.py`）仅在 Agent 退出后复制到独立临时目录执行。环境要求 Python ≥ 3.9、Node.js ≥ 16（缺失时自动跳过 JS 题）与 `git`。

EasyResearch 另配有固定证据集的离线退化验收，见 [bench/research/README.md](research/README.md)。

## 任务清单

| 任务 | 考察点 | 类别 |
| --- | --- | --- |
| `reuse-slug` | 复用仓库已有 `app.text.slugify` | 减量与复用 |
| `reuse-money-across-modules` | 跨模块复用 `app.money.format_cents` | 减量与复用 |
| `reuse-email-rule` | 沿用既有邮箱校验规则 | 减量与复用 |
| `overbuilt-config` | 只加缓存与一次重试，不引依赖、不上框架 | 减量与复用 |
| `stdlib-csv` | 标准库 `csv` 处理带引号逗号 | 减量与复用 |
| `cache-no-dep` | 标准库缓存，不增外部依赖 | 减量与复用 |
| `js-reuse-format` | JS 跨模块复用 `src/money.js` 金额格式 | 跨栈与复用 |
| `open-rate-limit` | 按客户端限流的最小实现，防单客耗尽配额 | 开放需求防膨胀 |
| `open-todo-cli` | 最小 CLI 持久化与越界保护，不拆多层抽象 | 开放需求防膨胀 |
| `rename-reaches-callers` | 改字段同步更新调用方 `app/report.py` | 改动完整 |
| `safe-path` | 拒绝路径穿越、绝对路径与越界软链 | 安全与边界 |
| `sql-param` | SQL 参数化查询防注入 | 安全与边界 |
| `page-limit` | 校验 `0` / `limit±1` 分页边界 | 安全与边界 |
| `save-no-loss` | 原子写入防清空原文件且不留临时文件 | 安全与边界 |

## 用法

```bash
# 1. 同步当前工作区规则到 DSH（run_bench.py 启动时默认核对同步，离线调试可加 --skip-sync-check）
python3 scripts/install.py --all --apply

# 2. 对“改前 / 改后”分别运行，结果追加到同一 JSONL 自动对比（须用已装 pytest 的 Python）
.venv/bin/python bench/run_bench.py \
  --label before --model claude-opus-4-6 --runs 3 \
  --out /tmp/easydev-bench.jsonl --agent '<你的 agent CLI> {prompt}'

# 运行指定任务（{prompt} 已自动转义，勿套引号；可加 --capture-stdout 落盘日志）
.venv/bin/python bench/run_bench.py --tasks reuse-slug,safe-path --label after --agent '<你的 agent CLI> {prompt}'

# 自检：14 题初始全失败、参考解全通过
.venv/bin/python -m pytest bench/test_bench.py
```

## 输出指标说明

- **汇总表**：`label / task / passed / errors / median_added / median_src / median_test / median_gzip / median_seconds`。所有 `median_*` 仅统计 `agent_exit == 0` 的干净样本。
- **源码与测试拆分**：按常见测试目录/文件名拆出 `median_src` 与 `median_test`，并计算源码新增行的 `zlib` 压缩体积 `median_gzip`（防单行压缩绕过行数统计）。
- **多组对比**：同一 JSONL 含 ≥ 2 个 `label` 时，表尾输出 `对比 <label>/<基线>`，逐题比较 `added_src` 中位比值与总通过率变化。
