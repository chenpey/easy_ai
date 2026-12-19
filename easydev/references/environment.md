# 模型与环境

宿主能力、基线与产物见 [workspace](workspace.md#宿主适配与能力降级)。

## 模型配置

除 `gate`（编排方指定）外，凡触发委派（含只读片与审查）开工必读；配置只控被委派角色，不改主代理模型。`quick` 单写不委派，不受约束。

### 配置来源与字段
唯一来源为可选 `~/.config/easydev/models.json`（缺文件默认各角色 `inherit`；无仓库/对话覆盖入口）：UTF-8 普通文件（拒软链）、≤512 KiB、禁重复键；无效或不可读即停派报错。角色代理由安装器生成；换模型改该文件后重跑 `python3 scripts/install.py --skills --apply`。

- `developer`/`reviewer`（必需）、`designer`（可选，缺省 `inherit`）：各含 `model`（`inherit`、宿主完整 ID，或只读角色的 `easyagy/<模型族>`；`developer` 禁 `easyagy/`，模型族不带档位后缀）与 `reasoning_effort`（`inherit` 或 `off/minimal/low/medium/high/xhigh/max`）。

### 推理深度
仅 `inherit` 或用户要求动态选档时按任务定档，已锁定非 `inherit` 不得改：机械实现 `low`/`off`；常规实现、设计权衡与定向审查 `medium`；跨边界契约、并发与失败顺序、高风险审查、难回滚迁移 `high` 起。设计与评审默认 `medium`，升档就近映射且须授权（有扩预算/闸口/方案选项时合并一次确认，未含按 `medium`）。主代理自选深度即非 `inherit`，写入者见 [角色与写入者](triage.md#角色与写入者)。

### 分派与生效核对
`easyagy/` 角色不走宿主路由，按 [easyagy 只读驱动](easyagy.md) 核 runner 与 `agy models` 在线模型族（去档位后缀）；meta 只记请求值，实际模型未知。

- **DSH**：`subagent` 新开上下文，先 `list_subagent_models` 核对并传 `provider`/`model`/`reasoning_effort`（`inherit` 省路由字段）；`subagent_fork` 继承模型，隔离受限。
- **Antigravity**：`invoke_subagent` 派 `easydev-<role>`；仅映射 `inherit`/`antigravity/flash`/`antigravity/pro` 且 effort=`inherit`，未列档位（含 `flash_lite`）暂停。
- **OpenCode**：`subagent` 传 `easydev-<role>`；`model=inherit` 且 effort 非 `inherit` 会生成 `disabled: true` 代理，即停派。

**兜底与重试**：无法映射、不在宿主在线列表（禁本地缓存旧条目）、宿主拒绝或代理 `disabled: true` 均停派报受阻，禁静默改 `inherit` 或自行降级。超时/限流重试 1 次（写片须先核首实例已停写无并发写）；派发失败、路由不可用或宿主熔断零重试，停派报受阻。实际模型与深度以工具返回为准（不可得标未知），报告列生效模型与派发统计。
