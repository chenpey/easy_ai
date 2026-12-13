---
name: easydev
description: >-
  编码、修复、重构、设计、计划、排障与审查；按风险选择 quick / normal / full / gate。适用于 coding 或显式调用；纯解释及非编码请求不启动开发流程。
metadata:
  version: "2.24.0"
---

# easydev

`quick` 单写由主代理；`normal`/`full` 写入者见 [workflow](references/workflow.md#full-编排)，多写见 [parallel](references/parallel.md#并行执行)；子代理直达 [roles.md](references/roles.md)。

## 入口与任务分流

默认 auto。仅 `design`/`plan`/`debug`/`review`/`audit`（只读）或 `demo`（`throwaway`）只交产物，不改业务代码、不跑全量检查。自问：**≥2 调用方？改共享契约且有未改方？无改前检查拦回归？用户要求独立审查？** 任一成立读 [workflow](references/workflow.md)。

**规模必答**（`F` 写文件/`M` 写集/`Q` 调查面/`V` 验证）：`M≥2`、`Q≥2` 或 `normal`/`full` `F≥6` 必读 [parallel](references/parallel.md#并行执行) 算 `W/R/Rev` 按质量闸并发，禁无据串行；`M≤1 ∧ Q≤1` 的 `quick` 零外链单写。

| 路径 | 条件与动作 |
| --- | --- |
| quick | 局部低风险、无第二视角信号：实施、验证、自查（`M≤1∧Q≤1` 仅读本页） |
| normal | 影响有界、具第二视角信号、非 full：独立定向审查，至多一次局部 P2 修复复审 |
| full | 高风险、重大外部契约/持久数据影响、关键不明或要闭环：门控设计、独立审查、有限修复 |
| gate | 外部传入设计：先审设计无分歧再开发自验，跳 `r/5` 交外部终审；高风险或重大外部契约/持久数据影响走 full（[gate 模式](references/workflow.md#gate-模式)） |

高风险边界（鉴权/支付/敏感数据/并发/破坏性/密码学/CI/供应链/生产日志等）见 [workflow](references/workflow.md#高风险边界)。

## 开始工作

读仓库约定、授权、Git 基线（提交与脏文件原内容，不含测试结果）、目标、调用方与测试；**改前不跑既有测试/构建摸底**（新红测与无 CI/旧记录的[纯重构](references/engineering.md#测试硬约束与选择)单次对照除外）。护未提交改动；高代价歧义走 [澄清](references/design.md#选项式澄清)。

## quick 执行核心

`quick` 在 `M≤1∧Q≤1` 只读本页，`M≥2`/`Q≥2` 必补读 [parallel](references/parallel.md#并行执行)、[environment](references/environment.md#模型配置)、[roles](references/roles.md#宿主-agent-映射)；涉性能声明/未知外部能力必补读 [engineering](references/engineering.md#验证调度与证据)。

1. **最小实现**：遵 `AGENTS.md` §5（不做无人要求的 → 复用仓库已有实现与模式 → 标准库/平台能力 → 已装依赖（不为少写几行引新依赖）→ 一眼能懂的直接写法（以理解与修改成本衡最小代码））。单次内联，≥2 处真实复用才提取；禁未要求抽象/配置/兼容；仅系统边界防错；低代价模糊需求先交最小版、末尾列省略项，高代价歧义先确认。同步调用方、契约与文档；不减边界校验、防数据丢失、安全、清理与可访问性；不手改生成产物；禁 `any`/空 catch。
2. **测试**：默认用户视角端到端测试、默认不写单测（按约定/风险自判层级并说明），不用 mock 隔离内部；只覆盖核心与关键失败路径，断言可观察行为，不新写 `unittest.TestCase`；解析/金额/安全/防数据丢失非平凡逻辑须留至少 1 个仓库内自动化回归检查（已覆盖免增）；新增/Bug 记红绿，重构验不变。
3. **验证调度**：用项目脚本；独立项并行，同区在跑或已过未失效的重叠检查不重跑；阻塞设硬超时，纯文档免跑代码检查；改后跑受影响快速检查，交前跑完整检查。
4. **修复上限**：同根因跨阶段限 3 次有新证据的候选修复（调查/环境不计），3 次仍失败即停。
5. **交付自查**：核调用方、证据、文档校准与风险；报改动、验证、未独立审查与限制，禁虚报。

## 按需加载

| 场景 | 模块 |
| --- | --- |
| 分流、normal/full/gate、预算与账本 | [workflow](references/workflow.md) |
| 模型配置、能力降级、基线与工作树 | [environment](references/environment.md) |
| 子代理角色卡 | [roles](references/roles.md) |
| 实现、测试、排障、重构与完成边界 | [engineering](references/engineering.md) |
| 澄清、设计门控、冻结产物与施工闸 | [design](references/design.md) |
| full/高风险独立审查与全仓审计 | [review](references/review.md) |
| 规模判片、并发写、只读与审查分片 | [parallel](references/parallel.md#并行执行) |

## 全程约束

- 授权在同一任务各阶段有效，换无关任务须重取；提交、推送、发布、部署与外发须明确授权；仅主代理控流程。
- 除 `gate`（编排方指定）外，凡触发委派（含只读片与审查）先按 [模型配置](references/environment.md#模型配置) 核实模型与派发，未核实不假定 `inherit`。
- 区分自查、独立审查与受阻；无委派能力暂停报受阻，授权后交审查包，不虚称闭环；预算与停止条件禁靠改名或换号绕过。
- `full` 账本用技能自带 `scripts/ledger.py` 维护（`init`/`bump`/`status`）；命令到上限以 `3` 退出，立即停并报用户。
