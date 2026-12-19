# easy_ai

面向 AI Agent 的通用技能与全局规则配置。

## 技能 (Skills)

| 名称 | 版本 | 说明 |
| --- | --- | --- |
| [EasyDev](easydev/README.md) | 2.39.0 | 跨模块/高风险开发、独立设计与审查、排障的按需编排（日常局部编码直接走全局 `AGENTS.md`）。 |
| [Easyagy](easyagy/README.md) | 0.7.0 | DSH 内的只读 design/review 工具，调用本地 Antigravity CLI（agy），可选公开只读 `search_web` 检索。 |
| [EasyResearch](easyresearch/README.md) | 1.3.0 | 面向复杂主题的多代理并行深度调研技能（子问题拆解、一手核验与带引用综合报告）。 |

## 安装

本仓库只支持 DSH。源文件与路径由 [`scripts/sync-manifest.json`](scripts/sync-manifest.json) 统一声明；DSH 从 `~/.dsh/AGENTS.md` 读取全局规则（安装器软链到 `~/.config/agent-rules/AGENTS.md`），并直接扫描共享技能目录 `~/.agents/skills`。写入前自动备份，可按需改用 `--rules` / `--skills`、`--check` 核对或 `--rollback` 回滚。

### 本地安装

```bash
# 在仓库根目录执行：安装全局规则 + 全部技能
python3 scripts/install.py --all --apply
```

### 从远端仓库安装

直接将以下提示词发给 Agent：

```text
请从 https://github.com/chenpey/easy_ai 安装或更新 DSH 的全局规则与 EasyDev、Easyagy、EasyResearch 技能：按仓库 scripts/sync-manifest.json 部署，保留本地修改。
```

## 仓库结构

- `agent-rules/`：`base.md`（底线规则）与 `profiles/default.md`（工程风格）；根 `AGENTS.md` 由 `scripts/install.py --compose` 合成，不手改。
- `agent-hooks/`：命令与写入守卫（`check_command.py`）与按需代码库地图（`codebase_map.py`）。本机配置写在 `~/.config/agent-hooks/allow.json`（默认不存在即不放宽）：`rm_allow_prefixes` 声明递归删除的额外前缀目录（绝对或 `~` 开头），`confirm_exempt` 列出免弹窗的 `force_ask` 规则（规则名 / `category` / `category.*` / `*`），豁免命中会改写到 `~/.cache/agent-hooks/audit.jsonl` 留痕（疑似凭据片段会掩码；`budget.ledger_extend`、`wrapper.env_split_unparsed` 与所有 `deny` 规则不可豁免）。
- `easydev/`、`easyagy/`、`easyresearch/`：按标准 `SKILL.md` 分发的按需技能。`easyagy` 是 DSH 调用的可选的只读 Gemini 设计/审查工具，不是宿主适配层。
- `bench/`：规则效果基准与调研离线验收，见 [bench/README.md](bench/README.md)。

## 本地校验

```bash
bash scripts/check.sh  # 全量静态门禁与单元测试（含 easyagy、安装契约、版本提取与模型配置）
```

## 许可协议

本仓库基于 [Apache-2.0](LICENSE) 协议开源。
