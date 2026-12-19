# 规则效果基准 (`bench/`)

14 个离线小任务（13 个 Python + 1 个 JavaScript ES Module），用于对比规则改动前后的**功能通过率**与**新增代码量**。隐藏检查（`check.py`）仅在 Agent 退出后复制到独立临时目录执行，这只防无意泄漏与工作区污染，不防同用户主动读取。环境要求 Python ≥ 3.9、Node.js ≥ 16（缺失时自动跳过 JS 题）与 `git`。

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
# 1. 同步三宿主规则、技能与角色代理（run_bench.py 启动时默认核对同步，离线调试可加 --skip-sync-check）
python3 scripts/install.py --all --apply

# 2. 对“改前 / 改后”分别运行，结果追加到同一 JSONL 自动对比（须用已装 pytest 的 Python）
.venv/bin/python bench/run_bench.py \
  --label before --model claude-opus-4-6 --runs 3 \
  --out /tmp/easydev-bench.jsonl --agent '<你的 agent CLI> {prompt}'

# 运行指定任务（{prompt} 已自动转义，勿套引号；可加 --capture-stdout 落盘日志）
.venv/bin/python bench/run_bench.py --tasks reuse-slug,safe-path --label after --agent '<你的 agent CLI> {prompt}'

# 显式指定对比基线（默认取首个有通过样本且 added_src 可比的 label；标签不存在直接报错）
.venv/bin/python bench/run_bench.py --label after --baseline before --agent '<你的 agent CLI> {prompt}'

# CI 门禁：仅当本次调用新产生的记录出现 infra 异常时退出码 1（默认关闭，不改变既有退出码）
# 口径：隐藏检查执行失败（check_error 非空）或 agent_exit 非 0 / 非整数如 timeout；模型做题/断言失败不触发
.venv/bin/python bench/run_bench.py --label after --fail-on-infra --out /tmp/easydev-bench.jsonl --agent '<你的 agent CLI> {prompt}'

# 自检：14 题初始全失败、参考解全通过
.venv/bin/python -m pytest bench/test_bench.py
```

## 输出指标说明

- **汇总表**：`label / task / passed / errors / median_added / median_src / median_test / median_gzip / median_seconds`。所有 `median_*` 仅统计 `agent_exit == 0` 的干净样本；汇总表不按 `passed` 过滤，对比与默认基线则要求 `passed is True`（失败 stub 不会拉低代码量）。
- **暂存与计量口径**：初始提交与 Agent 退出后的采集都执行对称的 `git add -A -f`，仅剔除 `__pycache__` 与 `.pytest_cache`；任务已有被忽略（`.gitignore` / `.git/info/exclude`）的文件（如 `node_modules` 等）进入 base，不误算为 Agent 新增，Agent 新写的被忽略源码仍计入。源码新增文本按 hunk 取 `+` 行拼成 UTF-8 字节块，非测试二进制文件按索引字节（`git show :path`，不跟随工作区软链）拼入同一块；`added_bytes` / `added_gzip` 是整块文本与二进制的总字节与 `zlib` 压缩体积，二进制 `added_src` 按每 40 字节一行向上取整估算。
- **源码与测试拆分**：按常见测试目录/文件名拆出 `median_src` 与 `median_test`，并计算源码新增内容的 `zlib` 压缩体积 `median_gzip`（防单行压缩绕过行数统计）。
- **多组对比**：同一 JSONL 含 ≥ 2 个 `label` 时，表尾为除基线外的每个 `label` 输出 `对比 <label>/<基线>`（可用 `--baseline LABEL` 指定基线）；只在两组的共同任务交集上统计通过率、比值与回归，缺共同任务则跳过并提示；即使比值与零基线计数全空也输出对比行，并在题集为子集时附注 `（共同 N 题）`。
- **infra 异常与 `--fail-on-infra`**：每条记录含 `check_error`（隐藏检查执行失败时为非空原因，如超时、pytest 退出码非 0/1、启动 OSError；旧 JSONL 缺该字段时按空字符串/False 兼容）。默认行为不变：即使存在 infra 异常进程仍退出 0。开启 `--fail-on-infra` 后，只检查**本次调用新产生的记录**（`--out` 文件中已有旧记录不参与），若任一记录 `check_error` 非空，或 `agent_exit` 非整数 0（非 0 整数、`timeout` 等），则汇总输出后以退出码 1 结束；`passed=False` 的模型做题失败/断言失败不会单独触发该旗标，`errors` 汇总列仍只统计 Agent 退出异常。
