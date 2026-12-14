---
name: easydev
description: >-
  跨模块或公共契约变更、高风险边界（鉴权/支付与敏感数据/并发与迁移/密码学/CI与IaC/供应链/生产日志）、独立代码审查与审计、系统设计与计划、复杂根因排障或并发分片时启用（cross-module, high-risk, review, design, debug），按风险分流 quick / normal / full / gate。日常局部低风险编码直接遵全局 AGENTS.md，无需启动本技能（未装全局规则或显式点名时除外）。
metadata:
  version: "2.29.0"
---

# easydev

日常局部低风险改动直接遵全局 `AGENTS.md`（未装全局规则或显式点名时走下方 `quick 执行核心`）。`quick` 单写由主代理；`normal`/`full` 写入者见 [角色与写入者](references/triage.md#角色与写入者)；子代理直达 [roles.md](references/roles.md)。

## 入口与任务分流

默认 auto。仅请求 `design`/`plan`/`debug`/`review`/`audit`（只读）或 `demo`（`throwaway`）时只交产物，不改业务代码、不跑全量检查：`design`/`plan` 读 [设计](references/design.md)，`review`/`audit` 读 [审查规程](references/review.md)，`debug` 读 [根因排障](references/debug.md#根因排障)。

自问四项：**① ≥2 个调用方？② 改共享契约且有未改方？③ 无改前检查拦回归？④ 要求独立审查？** 任一成立或涉 [高风险边界](references/triage.md#高风险边界) 时读 [分流判定](references/triage.md#分流判定)。

**规模判定**（`F` 写文件、`M` 互斥写模块、`Q` 调查面、`V` 验证批次）：`M≥2`、`Q≥2` 或 `normal`/`full` 下 `F≥6` 时必读 [并行执行](references/parallel.md#并行执行) 按质量闸并发；单模块单调查面的 `quick` 单写直走下方核心，零额外引用。

| 路径 | 条件与动作 |
| --- | --- |
| quick | 局部低风险、无第二视角信号：实施、验证、自查 |
| normal | 影响有界、具第二视角信号、非 full：独立定向审查，至多一次局部 P2 修复复审 |
| full | 高风险、重大外部契约/持久数据影响、关键不明或要闭环：门控设计、独立审查、有限修复 |
| gate | 外部传入冻结设计：先审设计无分歧再开发自验，跳 `r/5` 交外部终审；高风险或重大外部契约/持久数据影响走 full（[gate 模式](references/gate.md#gate-模式)） |

## 开始工作

读约定、授权、Git 基线（提交与脏文件原内容）、目标、全部受影响调用方与测试；高代价歧义走 [选项式澄清](references/clarify.md#选项式澄清)。准备新增函数/组件/模块且未掌握共享目录时，跑一次 `python3 ~/.config/agent-hooks/codebase_map.py </dev/null` 查既有导出（单点局部改动免跑；不可用则 `git ls-files` + `rg`）。**改前不跑既有测试/构建摸底**（新红测与无 CI/旧记录的[纯重构](references/engineering.md#测试硬约束与选择)单次对照除外）。护未提交改动。

## quick 执行核心

单模块 `quick` 只读本页；`M≥2`/`Q≥2` 补读 [parallel](references/parallel.md#并行执行)、[environment](references/environment.md#模型配置)、[roles](references/roles.md#宿主-agent-映射)；涉性能声明或未知外部能力补读 [engineering](references/engineering.md#验证调度与证据)。

1. **最小实现**：遵 `AGENTS.md` §5（不做无人要求的 → 复用仓库已有实现与模式 → 标准库/平台能力 → 已装依赖（不为少写几行引新依赖）→ 一眼能懂的直接写法（以理解与修改成本衡最小代码））。单次内联，≥2 处真实复用才提取；禁未要求抽象/配置/兼容；仅系统边界防错；低代价模糊需求先交最小版、末尾列省略项。同步调用方、契约与文档；不削减边界校验、防数据丢失、安全、清理与可访问性；禁手改生成物/`any`/空 catch。
2. **测试**：测公开行为与真实边界、不用 mock 隔离内部（应用层走端到端入口，纯库/算法/SDK 直测公开契约）；只测核心与关键失败，断言可观察行为，不新写 `unittest.TestCase`；解析/金额/安全/防数据丢失非平凡逻辑须留 ≥1 个仓库内自动化回归检查（已覆盖免增）；新增/Bug 记红绿，重构验不变。
3. **验证调度**：跑仓库脚本；独立项并行，未失效同范围检查不重跑；阻塞设硬超时，纯文档免跑代码检查；改后跑受影响快查，交前跑完整检查。
4. **修复上限**：同根因限 3 次有新证据的修复（调查/环境不计），3 次仍失败即停。
5. **交付自查**：核调用方、证据、文档校准与风险；报改动、验证、未独立审查与省略项/限制，禁虚报。

## 全程约束

- 授权在同一任务各阶段有效，换无关任务须重取；提交、推送、发布、部署与破坏性外发须明确授权；仅主代理控流程。
- 除 `gate` 外，凡委派（含只读/审查）先按 [模型配置](references/environment.md#模型配置) 核实模型与派发，未核实不假定 `inherit`。
- 区分自查/独立审查/受阻；无委派能力暂停报受阻，授权后交审查包，不虚称闭环；预算与停止条件禁靠改名/换号绕过。
- `full` 账本用 `scripts/ledger.py`（`init`/`bump`/`status`）；达上限以 `3` 退出即停报用户。
