# EasyDev

当前版本：`2.39.0`

EasyDev 面向跨模块/公共契约变更、高风险边界、独立审查/设计与排障的按需开发编排（日常局部低风险编码直接走全局 `AGENTS.md`）。入口轻量（≤4000 字节），详细规则按需加载。

## 安装

### 本地安装

```bash
# 在 easy_ai 仓库根目录执行
python3 scripts/install.py --skills --apply
```

### 从远端仓库安装

直接将以下提示词发给 Agent：

```text
请安装或更新 EasyDev：https://github.com/chenpey/easy_ai/tree/main/easydev
将 SKILL.md、references/ 和 scripts/ 安装到 ~/.agents/skills/easydev（保留本地修改，不安装测试或改模型配置）。
```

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

- **渐进式披露**：L0 入口 [SKILL.md](SKILL.md)（≤ 4000 B）覆盖分流与 `quick` 闭环；L1/L2 按路径与角色按需读取，受场景闭包棘轮约束。无全局规则时先读 [standalone.md](references/standalone.md)。
- **审改分离与预算**：主代理管分流与账本（`scripts/ledger.py`），子代理按 [角色索引](references/roles.md) 直达 `role-dev.md` / `role-review.md` / `role-design.md` 履职；同根因最多修 3 次，设计审查 `d/3`、施工审查 `r/5`。

![EasyDev 2.39.0 架构与上下文交接全景：按需激活、渐进式披露、三角色隔离、两本账预算与无损上下文交接](assets/easydev-mindmap.svg)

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

示例按 DSH 当前模型清单演示：`developer` 走 `magpie/ollama-cloud/deepseek-v4.1-flash:1214`，`reviewer`/`designer` 可写只读的 `easyagy/<模型族>`（如 `easyagy/gemini-4-hydrogen`），由 EasyDev 经 easyagy skill 调用本机 `agy` 做 Gemini 设计/代码审查；`developer` 用 `easyagy/` 会被配置校验拒绝，`R` 不接。档位另写 `reasoning_effort`，不要带 `-high` 等后缀；桥接契约见 [references/easyagy.md](references/easyagy.md)。

查看本地配置：

```bash
cat ~/.config/easydev/models.json
```

## 详细规则与维护

- 入口与核心：[SKILL.md](SKILL.md)、[角色索引](references/roles.md)、[triage.md](references/triage.md)、[full.md](references/full.md)、[gate.md](references/gate.md)
- 角色切片：[role-dev.md](references/role-dev.md)、[role-review.md](references/role-review.md)、[role-design.md](references/role-design.md)
- 专项细则：[parallel.md](references/parallel.md)、[design.md](references/design.md)、[engineering.md](references/engineering.md)、[review.md](references/review.md)、[audit.md](references/audit.md)、[untrusted-code.md](references/untrusted-code.md)、[debug.md](references/debug.md)、[clarify.md](references/clarify.md)、[standalone.md](references/standalone.md)
- 环境与工具：[environment.md](references/environment.md)、[workspace.md](references/workspace.md)、[easyagy.md](references/easyagy.md)、[ledger.py](scripts/ledger.py)
- 维护文档：[tests/README.md](tests/README.md)、[CHANGELOG.md](CHANGELOG.md)
