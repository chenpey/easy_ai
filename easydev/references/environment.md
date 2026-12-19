# 模型与环境

宿主能力、基线与产物见 [workspace](workspace.md#宿主适配与能力降级)。

## 模型配置

除 `gate`（编排方指定）外，凡触发委派（含只读片与审查）开工必读；配置只控被委派角色，不改主代理模型。`quick` 单写由主代理、不委派，不受本节约束。

### 配置来源
唯一来源为可选用户文件 `~/.config/easydev/models.json`；缺文件时各角色默认 `inherit`。无仓库配置/对话字段覆盖入口。
- 须为 UTF-8 JSON 普通文件（拒软链）、≤512 KiB、禁重复键；无效、不可读或读取受权拒时停派并报错，不静默回退。角色代理由安装器按该文件生成；临时换模型须先请用户改该文件并重跑 `python3 scripts/install.py --skills --apply`。

### 字段规范
- `developer` / `reviewer`（必需）、`designer`（可选，缺省 `inherit`）：各含 `model`（`inherit`、宿主完整 ID，或只读角色的 `easyagy/<模型族>`；`developer` 不得用 `easyagy/`，模型族不带 `-high` 等档位后缀）与 `reasoning_effort`（`inherit` 或 `off/minimal/low/medium/high/xhigh/max`）。

### 推理深度
仅未显式配置深度（`inherit`）或用户要求动态选档时按任务定档，已锁定非 `inherit` 深度不得改动：机械实现 `low`/`off`；常规实现、设计权衡与定向审查 `medium`；跨边界契约、并发与失败顺序、高风险审查、难回滚迁移 `high` 起。设计与评审默认 `medium`，升档按宿主档位就近映射且须授权；有扩预算/闸口/方案选项时须合并一次确认（标角色与档位），禁同批追问，未含则按 `medium` 执行。主代理自选深度即非 `inherit`，写入者见 [角色与写入者](triage.md#角色与写入者)。

### 分派与生效核对
`model` 以 `easyagy/` 开头的 `reviewer`/`designer` 不走宿主路由：均按 [easyagy 只读驱动](easyagy.md) 核 runner；重试沿用本段，meta 只记请求 model/effort，实际模型未知。

- **DSH**：`subagent` 新开上下文；先经 `list_subagent_models` 核对，传 `provider`/`model`/`reasoning_effort`（`inherit` 省略路由字段）；`subagent_fork` 继承当前模型，不能显式选档，隔离受限。
- **Antigravity**：用 `invoke_subagent` 派安装器生成的 `easydev-<role>` 命名代理；仅映射 `inherit`、`antigravity/flash`、`antigravity/pro` 且 effort=`inherit`，未列档位（含 `flash_lite`）暂停。
- **OpenCode**：`subagent` 传 agent ID `easydev-<role>`；模型/变体由安装器按 `models.json` 写进该代理；`model=inherit` 且 `reasoning_effort` 非 `inherit` 时生成 `disabled: true` 代理（无法表达变体），即停派，不静默丢 effort 或继承。

改唯一 `models.json` 后重装即切换宿主。无法映射、宿主拒绝或代理 `disabled: true` 即停派报受阻，不静默改 `inherit`、不自行降级或自干。回执未回显模型时实际模型记未知。超时或限流重试 1 次：只读片直接重试；写片先核实首实例已停写、无并发写入方可重试 1 次。派发失败、路由不可用或宿主熔断零重试，均停派报受阻。

实际模型与深度以工具返回为准，不可得标未知；报告列生效模型与派发统计。

禁用未声明或不在宿主在线列表的模型（含宿主本地缓存旧条目）；`easyagy/` 模型按 `agy models` 在线列表核对模型族（`族-档` 组合去掉档位后缀；见 [easyagy 只读驱动](easyagy.md)）。
