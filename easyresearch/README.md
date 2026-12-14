# EasyResearch

当前版本：`1.0.0`

EasyResearch 是面向复杂主题的通用多代理并行深度调研技能，适用于宽泛主题综述、多角度调查与深度横向对比；简单事实查询、单点查证或日常编码直接处理，无需启用本技能。

## 使用

| 宿主 | 显式调用 | 说明 |
| --- | --- | --- |
| Pi | `/skill:easyresearch <主题>` | 也可由自然语言触发 |
| Antigravity | `/easyresearch <主题>` | 也可由自然语言触发 |
| Codex | `$easyresearch <主题>` 或 `/skills` | 也可由自然语言触发 |

示例：

```text
/skill:easyresearch 调研 2026 年主流开源推理引擎在长上下文场景下的吞吐、显存占用与生态对比。
$easyresearch 深度分析某行业头部厂商的技术路线、定价策略与近期公告变化。
/easyresearch 对比主流向量数据库在亿级规模下的延迟、内存开销与运维成本。
```

按 Agent Skills 渐进披露规范，三宿主启动时仅将 `name` 与 `description`（Pi 另含路径）写入索引，`SKILL.md` 正文仅在命中调研任务或显式调用时按需加载，不常驻上下文。

## 工作流程

完整规程见 [SKILL.md](SKILL.md)，核心分为五步：

| 步骤 | 要点 |
| --- | --- |
| 1. 定向与拆解 | 仅在范围模糊时澄清；陌生/强时效主题先做 1 次快速摸底并锚定日期；宽泛主题拆为 3–5 个互不重叠子问题（慢速/高思考模型收紧为 2–3 个） |
| 2. 并行采集 | 并发派发调研子代理（禁改项目代码/配置与装依赖，仅可写临时调研目录或自身产物）；每轨道明确角度、时间范围、来源范围、8–12 次（上限 12 次）预算，并按 `claim \| 来源URL \| 原文摘录/数值 \| 置信度` 精炼回传 |
| 3. 一手证据纪律 | 优先核验原始文档、论文、公告与源码而非搜索摘要；关键数字附原始引文或输出；触及预算立即返回已核验结论与缺口 |
| 4. 收敛缺口与防拖尾 | 随结果返回交叉比对；单轨超时/失败至多重试 1 次，多数完成时放弃停滞拖尾轨道；至多 1 轮定向补查；仅高风险/强争议/数据密集型报告派发独立核查子代理 |
| 5. 综合交付 | 优先落盘到指定路径或产物目录（聊天仅留路径与关键决策），无落盘环境直接输出；2 句话顶层摘要 + 内联可点击引用 + 未决与局限小节 |

## 宿主能力映射与降级

`SKILL.md` 保持宿主中立，各宿主按实际工具集映射：

| 宿主 | 并发调研轨道 | 整页/动态页面读取 | 降级路径 |
| --- | --- | --- | --- |
| Antigravity | 若宿主已提供 `research` 子代理，优先并发派发；否则回退主会话顺序检索 | 若宿主已提供 `browser` 子代理，优先调用；否则用宿主网页读取工具 | 无内置子代理或工具受限时回退主会话顺序检索 |
| Pi | `subagent`（`researcher`，含 `web_search` / `fetch_content` / `source_check`；`scout` 仅用于代码库侦察，无网页工具） | `fetch_content`（或浏览器工具） | 无子代理扩展时在主会话按拆解维度顺序执行 |
| Codex / 其他宿主 | 宿主原生调研子代理 | 宿主网页抓取或浏览器工具 | 不支持子代理或无外网时，按本地资料或顺序检索并标明局限 |

注：宿主子代理工具本身可能带写权限（如 Pi `researcher` 含 `write` 用于落盘调研产物），“禁改项目代码/配置、禁装依赖”通过派发约束执行，不假设工具层硬只读。

## 安装

### 本地仓库安装器（推荐）

在仓库根目录通过安装器统一同步技能（默认安装 `SKILL.md` 与 `LICENSE` 到 `~/.agents/skills/easyresearch`，并为已安装宿主创建软链，带备份与 `--rollback`）：

```bash
python3 scripts/install.py --skills --apply
python3 scripts/install.py --skills --check
```

### 无本地 clone 手动安装

`scripts/install.py` 的远程模式仅支持 `--rules`；未克隆仓库时可直接拉取 `SKILL.md` 并为已安装宿主创建软链：

```bash
mkdir -p ~/.agents/skills/easyresearch
curl -fsSL --max-time 30 https://raw.githubusercontent.com/chenpey/easy_ai/main/easyresearch/SKILL.md \
  -o ~/.agents/skills/easyresearch/SKILL.md
```

之后按需在宿主技能目录（如 `~/.pi/agent/skills/easyresearch`、`~/.gemini/config/skills/easyresearch`）创建指向 `~/.agents/skills/easyresearch` 的软链即可。

## 来源与许可

- **上游来源**：改写并通用化自 Google Gemini demolab 的 [`skills/deep-research/SKILL.md`](https://github.com/google-gemini/demolab/blob/main/skills/deep-research/SKILL.md)。
- **许可协议**：沿用上游 **Apache-2.0** 协议（见仓库根目录 [LICENSE](../LICENSE)、技能目录 `LICENSE`（安装形态下随技能分发）与 `SKILL.md` frontmatter `license: Apache-2.0`）；本技能在其五步框架基础上做了中文化、跨宿主通用化、写边界/防注入约束、重试口径与精炼回传表等改写增强。
