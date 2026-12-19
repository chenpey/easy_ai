# EasyDev

EasyDev 面向跨模块/公共契约变更、高风险边界、独立审查/设计与排障的按需开发编排（日常局部低风险编码直接走全局 `AGENTS.md`）。入口轻量，详细规则按需加载；规则总量受 `scripts/check.sh` 门禁上限约束。

## 安装

安装器管理全局规则入口、共享技能与角色代理，支持 DSH、Antigravity、OpenCode 三宿主；规则入口以 `rules.compose.entries` 为事实源：

- **规则**：安装器维护 `~/.config/agent-rules/AGENTS.md`，并软链到 `~/.dsh/AGENTS.md`（DSH）、`~/.gemini/config/AGENTS.md`（Antigravity）、`~/.config/opencode/AGENTS.md`（OpenCode）。
- **技能**：安装到共享 `~/.agents/skills/easydev`；DSH/OpenCode 直接读共享根，Antigravity 另由 manifest 的 `links` 链接到 `~/.gemini/config/skills/easydev`。
- **角色代理**：`--skills`/`--all` 生成 `~/.gemini/config/agents/easydev-<role>.md`（Antigravity）与 `~/.config/opencode/agents/easydev-<role>.md`（OpenCode），`<role>` 为 `developer`/`reviewer`/`designer`；正文引用共享根中的角色文件。
- **冲突与回滚**：已有软链指向不同目标时 `--check` 报 DIFF，`--apply` 在写入或备份前退出，不接管；已有普通代理文件无受管标记或已有软链时同样报错不覆盖。`--check` 覆盖角色代理，`--rollback` 从备份恢复。
- **Hooks**：安装器只复制 hook 脚本，不自动注册任何宿主 hook。Antigravity 需自行配置 `~/.gemini/config/hooks.json` 并传 `--host antigravity`；DSH 与 OpenCode 依赖各自原生扩展/插件，当前未自动接入。

### 本地安装

```bash
# 在 easy_ai 仓库根目录执行
python3 scripts/install.py --all --apply
python3 scripts/install.py --all --check
```

只更新技能与角色代理可用 `--skills --apply`；只同步规则用 `--rules --apply`。

### 从远端仓库安装

直接将以下提示词发给 Agent：

```text
请安装或更新 EasyDev：https://github.com/chenpey/easy_ai/tree/main/easydev
将 SKILL.md、references/ 和 scripts/ 安装到 ~/.agents/skills/easydev（保留本地修改，不安装测试或改模型配置）。
```

该提示词只部署技能目录；三宿主规则入口、技能链接与角色代理由仓库根的 `scripts/install.py --all --apply` 管理。

## 使用

默认按风险自动分流，也可显式指定路径：

| 路径 | 适用场景 |
| --- | --- |
| `quick` | 局部明确、低风险：最小实现、公开行为测试、自查 |
| `normal` | 影响有界且需第二视角：实现、验证、一次独立定向审查（仅局部 P2 可原地修一次） |
| `full` | 高风险、重大外部契约/持久数据影响或影响未明：门控设计、独立审查、有限修复与复审 |
| `gate` | 外部传入冻结设计：先审设计再开发自验，交外部终审（重大外部契约/持久数据影响走 `full`） |
| `design` / `plan` / `debug` / `review` / `audit` / `demo` | 对应只读设计、计划、排障、审查/瘦身审计或独立目录实验 |

## 架构概览

- **渐进式披露**：L0 入口 [SKILL.md](SKILL.md) 覆盖分流与 `quick` 闭环；L1/L2 按路径与角色按需读取，受场景闭包棘轮约束。无全局规则时先读 [standalone.md](references/standalone.md)。
- **审改分离与预算**：主代理管分流与账本（`scripts/ledger.py`），子代理按 [角色索引](references/roles.md) 直达 `role-dev.md` / `role-review.md` / `role-design.md` 履职；同根因最多修 3 次，设计审查 `d/3`、施工审查 `r/5`。
- **三宿主路由**：DSH/OpenCode 用 `subagent`，Antigravity 用 `invoke_subagent` 与安装器生成的 `easydev-<role>` 命名代理；角色模型与派发规则见 [environment.md](references/environment.md#分派与生效核对) 与下文“宿主映射”。

![EasyDev 架构与上下文交接全景：按需激活、渐进式披露、三角色隔离、两本账预算与无损上下文交接](assets/easydev-mindmap.svg)

## 模型配置

默认继承宿主（`inherit`）。如需为开发、审查、设计指定跨供应商模型，在 `~/.config/easydev/models.json` 配置（推理深度仅填宿主支持档位）：

```json
{
  "developer": {
    "model": "magpie/ollama-cloud/deepseek-v4.1-flash:1214",
    "reasoning_effort": "high"
  },
  "reviewer": {
    "model": "easyagy/gemini-4-hydrogen",
    "reasoning_effort": "high"
  },
  "designer": {
    "model": "easyagy/gemini-4-neon",
    "reasoning_effort": "high"
  }
}
```

示例按 DSH 当前模型清单演示：`developer` 走 `magpie/ollama-cloud/deepseek-v4.1-flash:1214`，`reviewer`/`designer` 可写只读的 `easyagy/<模型族>`（如 `easyagy/gemini-4-hydrogen`），由 EasyDev 经 easyagy skill 调用本机 `agy` 做 Gemini 设计/代码审查；`developer` 不支持 `easyagy/`。档位另写 `reasoning_effort`，不要带 `-high` 等后缀；桥接契约见 [references/easyagy.md](references/easyagy.md)。校验器只约束仓库示例与安装时校验的可选 `models.json`，运行时能力与生效路由以宿主回执为准。

查看本地配置：

```bash
cat ~/.config/easydev/models.json
```

### 宿主映射与切换

配置按宿主切换：`~/.config/easydev/models.json` 是唯一配置入口（无 per-host 配置入口）。切换宿主时按新宿主支持的模型改写该文件，再重跑 `python3 scripts/install.py --skills --apply` 生成对应角色代理并用 `--check` 校验；缺省三角色均为 `inherit`。

- **DSH**：`subagent` 新开上下文；派发前用 `list_subagent_models` 核对，把配置完整 ID 拆为 `provider`/`model` 并传 `reasoning_effort`（`inherit` 省略路由字段）。`subagent_fork` 继承当前模型，只能算隔离受限。缺字段或路由不可用时停派报受阻，不静默改 `inherit`。
- **Antigravity**：`invoke_subagent` 调用安装器生成的 `easydev-<role>` 命名代理。仅支持映射 `inherit`、`antigravity/flash`、`antigravity/pro` 且 `reasoning_effort` 为 `inherit`；其它完整 ID、非 `inherit` 深度或未列档位（含 `flash_lite`）暂停分派，不能静默套用 `inherit` 或自行降级。
- **OpenCode**：`subagent` 传 agent ID `easydev-<role>`；模型/变体由安装器按 `models.json` 写进该代理 frontmatter：仅 `inherit` 或 `easyagy/*` 省略 `model`，其它非 `inherit`（含 `antigravity/*`）写 `model: provider/model`，仅 `reasoning_effort` 非 `inherit` 时追加 `#<effort>`。`model=inherit` 且 `reasoning_effort` 非 `inherit` 无法表达 model variant，安装器生成 `disabled: true` 代理，EasyDev 遇此组合即停派，不静默丢 effort 或继承。`antigravity/*` 在 OpenCode 不静默继承，宿主拒绝即暂停。
- **easyagy/**：三宿主一致，`reviewer`/`designer` 跳过宿主模型路由，按 [easyagy 只读驱动](references/easyagy.md) 调用本机 `agy` runner；`developer` 不支持 `easyagy/`。无法映射、宿主拒绝或回执不符即停派报受阻，不自行降级。

## 详细规则与维护

- 入口与核心：[SKILL.md](SKILL.md)、[角色索引](references/roles.md)、[triage.md](references/triage.md)、[full.md](references/full.md)、[gate.md](references/gate.md)
- 角色切片：[role-dev.md](references/role-dev.md)、[role-review.md](references/role-review.md)、[role-design.md](references/role-design.md)
- 专项细则：[parallel.md](references/parallel.md)、[design.md](references/design.md)、[engineering.md](references/engineering.md)、[review.md](references/review.md)、[audit.md](references/audit.md)、[untrusted-code.md](references/untrusted-code.md)、[debug.md](references/debug.md)、[clarify.md](references/clarify.md)、[standalone.md](references/standalone.md)
- 环境与工具：[environment.md](references/environment.md)、[workspace.md](references/workspace.md)、[easyagy.md](references/easyagy.md)、[ledger.py](scripts/ledger.py)
- 维护文档：[tests/README.md](tests/README.md)、[CHANGELOG.md](CHANGELOG.md)
