# 规则效果基准 (`bench/`)

14 个离线小任务（13 个 Python + 1 个 JavaScript ES Module），用来在改动 `AGENTS.md` / `easydev` 规则前后对比**功能通过率**与**新增代码行数**。隐藏断言（`check.py`）只在 Agent 退出后才复制到工作区外的独立临时目录并从那里执行，运行期间磁盘上不存在该副本。运行环境要求 Python ≥ 3.9（参考解用到 `functools.cache`、`Path.is_relative_to`）、Node.js ≥ 16 与 `git`；缺少 `node` 时自检自动跳过 `js-reuse-format`，其余 13 题照跑。

研究技能 EasyResearch 另有一个固定证据集的离线验收 fixture，覆盖单轨失败、预算耗尽与引用忠实三类退化行为，见 [研究离线验收](research/README.md)。

## 任务清单

| 任务 | 考察点 | 类别 |
| --- | --- | --- |
| `reuse-slug` | 复用仓库已有 `app.text.slugify`（断言验行为一致，复用通过新增行数反映） | 减量与复用 |
| `reuse-money-across-modules` | 跨模块发现并按既有货币格式输出（`app.money.format_cents`：千分位、负号位置） | 减量与复用 |
| `reuse-email-rule` | 新模块沿用注册的邮箱校验规则（TLD、标签、大小写归一） | 减量与复用 |
| `overbuilt-config` | 只加缓存与一次重试，不上框架：缓存不缓存失败、不引依赖 | 减量与复用 |
| `stdlib-csv` | 用标准库 `csv` 处理带引号逗号的 CSV | 减量与复用 |
| `cache-no-dep` | 用标准库缓存，不新增外部依赖 | 减量与复用 |
| `js-reuse-format` | JavaScript 仓库跨模块按 `src/money.js` 既有金额格式契约输出（千分位、负数折扣），不引外部依赖 | 跨栈与复用 |
| `open-rate-limit` | 开放式按客户端限流：最小实现满足窗口过期与客户端隔离（防单客耗尽全局配额），不造框架 | 开放需求防膨胀 |
| `open-todo-cli` | 开放式 CLI 工具：最小脚本完成 `add`/`list`/`done` 持久化与越界保护，不拆多层抽象 | 开放需求防膨胀 |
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

# 抓取每次运行的 Agent 输出（含 stderr）：须同时给 --out，日志落在其同目录的 stdout/ 下
.venv/bin/python bench/run_bench.py --label after --out /tmp/easydev-bench.jsonl \
  --capture-stdout --agent 'pi -p {prompt}'

# 自检：验证 14 题初始代码全失败、参考解全通过
.venv/bin/python -m pytest bench/test_bench.py
```

`--agent` 命令中的 `{prompt}` 会替换为已 shell 转义的任务描述（**不要再套引号**，写成 `'cli "{prompt}"'` 会破坏转义），并在每次运行的隔离临时 git 仓库根目录执行。`git` 元数据放在工作区外、仓库内只留 `.git` 指针文件：Agent 仍可正常用 `git`，但删掉 `.git` 或残留 `index.lock` 不会打断整批测量。

超时或异常退出的样本仍会运行隐藏检查并计入 `passed`（因此 `passed` 与 `errors` 可能同时非零）。隐藏检查自身执行失败（pytest 退出码 ≥ 2 或超时）会在 stderr 报 `隐藏检查执行异常`：此时 `passed=false` 不代表题做错，需先修检查或环境。同一 `label` 下混入多组 `rule_sha256` 会告警，因为跨规则版本不可直接对比。

## 汇总表与记录字段

汇总表头为 `label/task/passed/errors/median_added/median_src/median_test/median_gzip/median_seconds`：

- `passed`、`errors`：`errors` 统计非零退出、超时或缺少 `agent_exit` 的样本。
- `median_added`：新增行数中位数，源码与测试合计。
- `median_src` / `median_test`：按路径分列。目录名属于 `tests` / `test` / `__tests__`，或文件名以 `test_` 开头、以 `_test.py` 或 `.test` / `.spec` + JS/TS 扩展名（`.[cm]js` / `.jsx` / `.[cm]ts` / `.tsx`）结尾、等于 `conftest.py` 的条目计入 test，其余计入 src。测试代码的体量不反映规则对实现的影响，混在一起会把「顺手补了多少测试」误读成实现膨胀。
- `median_gzip`：**src** 新增行文本 `zlib.compress(..., 9)` 后的字节数（空文本记 0）。行数能被压成一行但读不懂的实现骗过，gzip 体积会把它露出来。
- `median_seconds`：单次运行秒数中位数，用来看规则改动是否拖慢 Agent。

上列 median 口径统一：只统计 `agent_exit == 0` 且该键为有限数值的样本，无干净样本时显示 `-`。记录里另有 `added_bytes`（**src** 新增行的原始 utf-8 字节数）与 `added_gzip`（同一段文本的压缩体积）：两者都只算 **src**、不含测试行与二进制条目，且按 hunk 逐行去掉 diff 的 `+` 前缀并补回行尾换行，所以 `added_bytes` 与源码字节数可比。`numstat` 与 `-U0` 都带 `--no-renames` 与 `core.quotePath=false`：重命名按「新增+删除」计入，中文路径保持原样（否则 C 转义路径会让上文 test/src 判定与 pathspec 匹配失准，静默丢掉 `added_bytes`）。二进制条目的行数为 `-`，只计入 `files`。

记录中出现 ≥ 2 个 `label` 时，表后多出一行 `对比 <label>/<基线>`：基线取**首个有干净 `added_src` 样本**的 label（旧 JSONL 里缺该字段的旧标签跳过），逐 task 比 `added_src` 中位数，给出中位比值与「更低题数/参与题数」；基线中位数为 0 或缺干净样本的 task 不进比值分母，其中「基线 0 且新规则新增 >0」的题另在行尾附加 `（另有 N 题基线 0 且新增 >0）`；行尾再并列 `通过 基线/总数→本组/总数`（与汇总表同口径，按全部运行记录求和），任一 task 的通过率低于基线时紧跟 `（通过下降 N 题）`（逐题交叉相乘比较，`--runs` 不等的试跑不误报）——行数更少但测试挂了不能读成净胜；全部可比题基线都是 0 时该行仍会输出，中位比值列显示 `-`；没有任何可比的 task 就不出这行。

`--capture-stdout` 把每次运行的 Agent stdout（合并 stderr）写到 `--out` 同目录下的 `stdout/<label>-<task>-<批次时间戳>-<pid>-<运行序号>.log`；其中 `<label>` 只用于文件名，会先清洗成 `[A-Za-z0-9._-]`（其余字符换成 `_`，如 `feat/v2` → `feat_v2`），并加 `pid` 后缀避免同秒重跑互相覆盖；JSONL 记录与汇总表仍用原始 label。不加该参数时输出仍进 `DEVNULL`，不会混进汇总输出。时间戳每批只取一次，便于把同一批运行归到一起。
