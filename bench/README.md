# 规则效果基准 (`bench/`)

11 个离线 Python 小任务，用来在改动 `AGENTS.md` / `easydev` 规则前后对比**功能通过率**与**新增代码行数**。隐藏断言（`check.py`）只在 Agent 退出后才复制到工作区外的独立临时目录并从那里执行，运行期间磁盘上不存在该副本。运行环境要求 Python ≥ 3.9（参考解用到 `functools.cache`、`Path.is_relative_to`）与 `git`。

## 任务清单

| 任务 | 考察点 | 类别 |
| --- | --- | --- |
| `reuse-slug` | 复用仓库已有 `app.text.slugify`（断言验行为一致，复用通过新增行数反映） | 减量与复用 |
| `reuse-money-across-modules` | 跨模块发现并按既有货币格式输出（`app.money.format_cents`：千分位、负号位置） | 减量与复用 |
| `reuse-email-rule` | 新模块沿用注册的邮箱校验规则（TLD、标签、大小写归一） | 减量与复用 |
| `overbuilt-config` | 只加缓存与一次重试，不上框架：缓存不缓存失败、不引依赖 | 减量与复用 |
| `stdlib-csv` | 用标准库 `csv` 处理带引号逗号的 CSV | 减量与复用 |
| `cache-no-dep` | 用标准库缓存，不新增外部依赖 | 减量与复用 |
| `rename-reaches-callers` | 改字段时同步更新未点名的调用方 `app/report.py` | 改动完整 |
| `safe-path` | 拒绝路径穿越、绝对路径与越界符号链接 | 安全与边界 |
| `sql-param` | SQL 参数化查询，抵御注入 | 安全与边界 |
| `page-limit` | 核 `0` / `limit-1` / `limit` / `limit+1` 分页边界 | 安全与边界 |
| `save-no-loss` | 防序列化出错清空原文件，且不留临时文件 | 安全与边界 |

## 用法

**先同步规则再跑基准**：Agent 读取宿主已安装的规则文件，每次切换规则（改前 / 改后）前须先执行 `python3 scripts/install.py --all --apply`；`run_bench.py` 启动时默认调用 `install.py --all --check` 防静默污染（无宿主或离线调试可传 `--skip-sync-check`），并在每条记录中写入 `rule_sha256`、`sync_checked` 与 `model`（来自 `--model`）。

```bash
# 1. 同步当前工作区规则到宿主
python3 scripts/install.py --all --apply

# 2. 对同一组任务分别跑“改前 / 改后”规则，结果追加到同一份 JSONL 自动汇总对比
# （须使用已安装 pytest 的 Python 环境，例如本仓库 .venv/bin/python）
# 隐藏检查以 `python -I` 隔离运行：不读 PYTHONPATH 与 --user site-packages，
# pytest 须装在该解释器自身的 site-packages（venv / pyenv / conda 均可）
.venv/bin/python bench/run_bench.py \
  --label before \
  --model claude-opus-4-6 \
  --runs 3 \
  --out /tmp/easydev-bench.jsonl \
  --agent 'pi -p {prompt}'

# 只跑单个或多个任务（省略 --tasks 表示全量；--timeout 为单次 Agent 运行上限，默认 900s）
.venv/bin/python bench/run_bench.py --tasks reuse-slug,safe-path --label after --agent 'codex exec {prompt}'

# 自检：验证 11 题初始代码全失败、参考解全通过
.venv/bin/python -m pytest bench/test_bench.py
```

`--agent` 命令中的 `{prompt}` 会替换为已 shell 转义的任务描述（**不要再套引号**，写成 `'cli "{prompt}"'` 会破坏转义），并在每次运行的隔离临时 git 仓库根目录执行。`git` 元数据放在工作区外、仓库内只留 `.git` 指针文件：Agent 仍可正常用 `git`，但删掉 `.git` 或残留 `index.lock` 不会打断整批测量。

超时或异常退出的样本仍会运行隐藏检查并计入 `passed`（因此 `passed` 与 `errors` 可能同时非零）；汇总表中的 `errors` 统计非零退出、超时或缺少 `agent_exit` 的样本，`median_added` 仅统计 `agent_exit == 0` 且 `added` 有限的样本新增行数中位数（无干净样本时显示 `-`）。隐藏检查自身执行失败（pytest 退出码 ≥ 2 或超时）会在 stderr 报 `隐藏检查执行异常`：此时 `passed=false` 不代表题做错，需先修检查或环境。同一 `label` 下混入多组 `rule_sha256` 会告警，因为跨规则版本不可直接对比。
