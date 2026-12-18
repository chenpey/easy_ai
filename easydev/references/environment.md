# 模型与环境

宿主能力、基线与产物见 [workspace](workspace.md#宿主适配与能力降级)。

## 模型配置

除 `gate`（编排方指定）外，凡触发委派（含只读片与审查）开工必读；配置只控被委派角色，不改主代理模型。`quick` 单写由主代理、不委派，不受本节约束。

### 来源优先级
对话字段覆盖 > 对话指定文件 > 用户配置（`~/.config/easydev/models.json`）> 内置默认（三角色均 `inherit`）。
- **单源不合并**：选中最高优先级文件后再叠对话覆盖；选中文件无效或不可读时暂停分派并报错，不静默回退。须为 UTF-8 JSON 普通文件（拒软链）、≤512 KiB、禁重复键。对话相对路径按 `repo_root`（否则 cwd）解析；读取受权拒按不可读处理。
- **无仓库级配置入口**：任务仓库目录下的 `.easydev/models.json` 之类文件**不被读取**；仓库专用配置只能由用户在对话中显式传 `models_file`，按「对话指定文件」处理。

### 字段规范
- `developer` / `reviewer`（必需）、`designer`（可选，缺省 `inherit`）：各含 `model`（`inherit`、宿主完整 ID，或只读角色的 `easyagy/<模型族>`；`developer` 不得用 `easyagy/`，模型族不带 `-high` 等档位后缀）与 `reasoning_effort`（`inherit` 或 `off/minimal/low/medium/high/xhigh/max`）。

### 推理深度
仅未显式配置深度（`inherit`）或用户要求动态选档时按任务定档，已锁定非 `inherit` 深度不得改动：机械实现 `low`/`off`；常规实现、设计权衡与定向审查 `medium`；跨边界契约、并发与失败顺序、高风险审查、难回滚迁移 `high` 起。设计与评审默认 `medium`，升档按宿主档位就近映射且须授权；有扩预算/闸口/方案选项时须合并一次确认（标角色与档位），禁同批追问，未含则按 `medium` 执行。主代理自选深度即非 `inherit`，写入者见 [角色与写入者](triage.md#角色与写入者)。

### 分派与生效核对
`model` 以 `easyagy/` 开头的 `reviewer`/`designer` 跳过本段：不走 `subagent` 模型字段，改按 [easyagy 只读驱动](easyagy.md) 核 runner；重试沿用本段，其 meta 只记请求的 model/effort，实际模型记未知。

DSH 派独立角色用 `subagent` 新开上下文；`subagent_fork` 继承当前模型，不能显式选档。派发前按当前工具声明核对并传路由：若当前提供 `list_subagent_models`，先用它核对 provider/model/effort 与可用路由；`subagent` 暴露 `provider`/`model`/`reasoning_effort` 字段时按 DSH 当前模型清单把配置完整 ID 分列为 provider 与 model（`inherit` 省略路由字段），缺字段或路由不可用时停派报受阻，不静默改 `inherit` 或自干。派发回执未回显模型时实际模型记未知。派发超时或限流重试 1 次；派发失败、路由不可用或宿主熔断零重试，均停派报受阻。

实际模型与深度以工具返回为准，不可得标未知；报告列生效模型与派发统计。

角色模型只取本节优先级来源，临时换模型须先问用户并记理由。禁用未在配置声明、或不在宿主在线模型列表中的模型（含仅存于宿主本地缓存的旧条目）；`easyagy/` 模型按 `agy models` 在线列表核对模型族（`族-档` 组合去掉档位后缀；见 [easyagy 只读驱动](easyagy.md)）。
