# easy_ai

面向 AI Agent 的通用技能与全局规则配置，支持 DSH、Antigravity 与 OpenCode 三个宿主。

## 技能 (Skills)

| 名称 | 版本 | 说明 |
| --- | --- | --- |
| [EasyDev](easydev/README.md) | 2.41.0 | 跨模块/高风险开发、独立设计与审查、排障的按需编排（日常局部编码直接走全局 `AGENTS.md`）。 |
| [Easyagy](easyagy/README.md) | 0.7.2 | 只读 design/review 工具，调用本地 Antigravity CLI（agy），可选公开只读 `search_web` 检索。 |
| [EasyResearch](easyresearch/README.md) | 1.3.1 | 面向复杂主题的多代理并行深度调研技能（子问题拆解、一手核验与带引用综合报告）。 |

## 安装

[`scripts/sync-manifest.json`](scripts/sync-manifest.json) 声明规则入口、共享 hook 脚本与技能目标；角色代理由 `~/.config/easydev/models.json` 生成。写入前自动备份，可用 `--rules` / `--skills` / `--all` 选择组件，用 `--check` 核对、`--apply` 写入、`--rollback` 回滚。

安装后的入口与链接：

| 宿主 | 全局规则入口 | 技能 |
| --- | --- | --- |
| DSH | `~/.dsh/AGENTS.md` | 直接扫描 `~/.agents/skills/` |
| Antigravity | `~/.gemini/config/AGENTS.md` | `~/.gemini/config/skills/<name>` 软链到 `~/.agents/skills/<name>` |
| OpenCode | `~/.config/opencode/AGENTS.md` | 直接扫描 `~/.agents/skills/` |

三个规则入口都是 `~/.config/agent-rules/AGENTS.md` 的软链。`--skills` / `--all` 还会安装角色代理：Antigravity 的 `~/.gemini/config/agents/easydev-<role>.md` 与 OpenCode 的 `~/.config/opencode/agents/easydev-<role>.md`（`<role>` 取 EasyDev 配置的角色键）。代理正文引用共享技能里的 `role-dev.md` / `role-review.md` / `role-design.md`（展开后的 HOME 绝对路径）并带固定受管标记；带标记的文件会随配置更新，用户自建的同名文件与指向别处的软链不会被覆盖。

### 模型配置与宿主切换

未配置时各角色继承宿主（`inherit`）；可选配置为 `~/.config/easydev/models.json`（普通文件、非软链、≤512 KiB、严格 JSON）。字段 schema、OpenCode/Antigravity 映射与切换/回滚说明统一见 [EasyDev 模型配置](easydev/README.md#模型配置)。修改配置后执行 `python3 scripts/install.py --skills --apply`，用 `--check` 核对；回滚执行 `python3 scripts/install.py --rollback`。

### 本地安装

```bash
# 在仓库根目录执行：安装全局规则 + 全部技能 + 角色代理
python3 scripts/install.py --all --apply
```

### 从远端仓库安装

直接将以下提示词发给 Agent：

```text
请从 https://github.com/chenpey/easy_ai 安装或更新 DSH、Antigravity 与 OpenCode 的全局规则、EasyDev、Easyagy、EasyResearch 技能与 EasyDev 角色代理：按仓库 scripts/sync-manifest.json 部署，保留本地修改。
```

## Hooks

安装器只把 `agent-hooks/` 下的 `check_command.py` 与 `codebase_map.py` 复制到 `~/.config/agent-hooks/`，不会注册任何宿主 hook。Antigravity 的 `~/.gemini/config/hooks.json` 手动注册示例（含 `--host antigravity` 与旧 matcher 说明）见 [agent-hooks/README.md](agent-hooks/README.md)。DSH 与 OpenCode 使用各自宿主的原生插件/权限机制，本仓库尚未自动接入，也不宣称 `check_command.py` 已可作为它们的 hook 使用。

## 仓库结构

- `agent-rules/`：`base.md`（底线规则）与 `profiles/default.md`（工程风格）；根 `AGENTS.md` 由 `scripts/install.py --compose` 合成，不手改。
- `agent-hooks/`：命令与写入守卫（`check_command.py`）、按需代码库地图（`codebase_map.py`）及注册说明（[README](agent-hooks/README.md)）。本机配置写在 `~/.config/agent-hooks/allow.json`（默认不存在即不放宽）：`rm_allow_prefixes` 声明递归删除的额外前缀目录（绝对或 `~` 开头），`confirm_exempt` 列出免弹窗的 `force_ask` 规则（规则名 / `category` / `category.*` / `*`），豁免命中会改写到 `~/.cache/agent-hooks/audit.jsonl` 留痕（疑似凭据片段会掩码；`budget.ledger_extend`、`wrapper.env_split_unparsed`、`wrapper.recursion_limit`、`wrapper.dynamic_command` 与所有 `deny` 规则不可豁免）。
- `bench/`：本地 Agent 编码能力基准（任务、参考解、隐藏检查与运行入口）。
- `easydev/`、`easyagy/`、`easyresearch/`：按标准 `SKILL.md` 分发的按需技能。`easyagy` 是可选的只读 Gemini 设计/审查工具，详见各技能 README。

## 本地校验

```bash
bash scripts/check.sh  # 全量静态门禁与单元测试（含 easyagy、安装契约、版本提取与模型配置）
```

## 许可协议

本仓库基于 [Apache-2.0](LICENSE) 协议开源。
