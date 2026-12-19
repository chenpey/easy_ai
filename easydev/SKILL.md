---
name: easydev
description: >-
  跨模块或公共契约变更、高风险边界（鉴权/支付与敏感数据/并发与迁移/密码学/CI与IaC/供应链/生产日志）、独立代码审查与审计、系统设计与计划、复杂根因排障或并发分片时启用（cross-module, high-risk, review, design, debug）。日常局部低风险编码直接遵配套全局 AGENTS.md，无需启动本技能（显式点名亦启用）。
license: Apache-2.0
metadata:
  version: "2.41.0"
---

# easydev

默认已配套安装全局 `AGENTS.md`（日常局部低风险改动直接遵之）。`quick` 单写由主代理；`normal`/`full` 写入者见 [角色与写入者](references/triage.md#角色与写入者)；角色索引见 [roles](references/roles.md)。

## 入口与任务分流

默认 auto。仅请求 `design`/`plan`/`debug`/`review`/`audit`（只读）或 `demo`（`throwaway`）时只交产物，不改业务代码、不跑全量检查：`design`/`plan`/`demo` 读 [设计](references/design.md)，`review`/`audit` 读 [审查规程](references/review.md)（审计再读 [audit](references/audit.md)），`debug` 读 [根因排障](references/debug.md#根因排障)。

自问四项：**① ≥2 个调用方？② 改共享契约且有未改方？③ 无改前检查拦回归？④ 要求独立审查？** 任一成立或涉 [高风险边界](references/triage.md#高风险边界) 时读 [分流判定](references/triage.md#分流判定)。

**规模判定**：涉及 ≥2 个互斥写模块、≥2 个只读调查面，或 `normal`/`full` 改 ≥6 个文件时必读 [并行执行](references/parallel.md#并行执行) 积极并发（`full` 满足质量闸默认多片并行提速）；单模块单调查面的 `quick` 单写直走下方核心。

| 路径 | 条件与动作 |
| --- | --- |
| quick | 局部低风险、无第二视角信号：实施、验证、自查 |
| normal | 影响有界、具第二视角信号、非 full：独立定向审查，至多一次局部 P2 修复复审 |
| [full](references/full.md) | 高风险、重大外部契约/持久数据影响、关键不明或要闭环：门控设计、积极并发、独立审查、有限修复 |
| gate | 外部传入冻结设计：先审设计无分歧再开发自验，跳 `r/5` 交外部终审（边界见 [gate 模式](references/gate.md#gate-模式)） |

## 开始工作

按 `AGENTS.md` §1/§2/§6 读约定、基线、全部受影响调用方与测试；高代价歧义走 [选项式澄清](references/clarify.md#选项式澄清)。

## quick 执行核心

单模块 `quick` 仅读全局 `AGENTS.md` 与本页；`M≥2`/`Q≥2` 补读 [parallel](references/parallel.md#并行执行)、[environment](references/environment.md#模型配置)、[roles](references/roles.md)；涉性能声明或未知外部能力补读 [engineering](references/engineering.md#验证调度与证据)。

1. **实施**：遵 `AGENTS.md` §1/§5，同步调用方、契约与文档，列刻意省略项。
2. **验证**：遵 `AGENTS.md` §6，改后跑受影响快查，交前跑完整检查。
3. **交付**：遵 `AGENTS.md` §8，明示仅自查、未独立审查。

## 全程约束

- 仅主代理控流程；预算与停止条件禁靠改名/换号绕过。
- 除 `gate` 外，凡委派（含只读/审查）先按 [模型配置](references/environment.md#模型配置) 核实模型与派发，未核实不假定 `inherit`。
- 区分自查/独立审查/受阻；无委派能力按 [能力降级](references/workspace.md#能力降级与审查包) 暂停确认，不虚称闭环。
- `full` 账本用 `scripts/ledger.py`（`init`/`bump`/`status`）；达上限以 `3` 退出即停报用户。
