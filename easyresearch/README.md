# EasyResearch

当前版本：`1.1.0`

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
| 4. 收敛缺口与防拖尾 | 随结果返回交叉比对；单轨超时/失败至多重试 1 次，多数完成时放弃停滞拖尾轨道；至多 1 轮定向补查；仅高风险/强争议/数据密集型报告派发独立核查子代理，同受 8–12 次（上限 12 次）预算并按要点表回传核验结论 |
| 5. 综合交付 | 用户指定路径优先，否则用宿主显式提供的会话产物目录；不可用或写入失败时直接输出并说明未落盘，成功后回报实际路径；2 句话顶层摘要 + 内联可点击引用 + 未决与局限小节 |

## 宿主能力映射与降级

`SKILL.md` 保持宿主中立；宿主工具映射、派发槽位与目录差异见 [references/host-adaptation.md](references/host-adaptation.md)。Antigravity 优先映射 `research`/`browser`，Pi 使用 `researcher`/`fetch_content`，Codex 原生扫描共享目录 `~/.agents/skills` 并使用原生子代理与网页工具；能力缺失时回退主会话顺序检索并标明局限。

## 安装

### 本地仓库安装器（推荐）

在父仓库 `easy_ai` 根目录（`easyresearch/` 的上一级）执行安装器。它会将 `SKILL.md`、`LICENSE` 与 `references/` 安装到 `~/.agents/skills/easyresearch`，并为 Pi、Antigravity 创建专用目录软链，带备份与 `--rollback`。Codex 原生扫描 `~/.agents/skills`（0.177.4 实测），无需额外软链；旧版若不识别再手动链接到 `~/.codex/skills/easyresearch`。

```bash
# 在 easy_ai 根目录执行
python3 scripts/install.py --skills --apply
python3 scripts/install.py --skills --check

# 也可显式指定需要创建专用软链的宿主
python3 scripts/install.py --skills --hosts pi,antigravity --apply
```

### 无本地 clone 手动安装

`scripts/install.py` 的远程模式仅支持 `--rules`；未克隆仓库时可直接拉取运行文件，再为已安装宿主创建软链：

```bash
mkdir -p ~/.agents/skills/easyresearch/references
curl -fsSL --max-time 30 https://raw.githubusercontent.com/chenpey/easy_ai/main/easyresearch/SKILL.md \
  -o ~/.agents/skills/easyresearch/SKILL.md
curl -fsSL --max-time 30 https://raw.githubusercontent.com/chenpey/easy_ai/main/easyresearch/LICENSE \
  -o ~/.agents/skills/easyresearch/LICENSE
curl -fsSL --max-time 30 https://raw.githubusercontent.com/chenpey/easy_ai/main/easyresearch/references/host-adaptation.md \
  -o ~/.agents/skills/easyresearch/references/host-adaptation.md
```

之后按需为 Pi（`~/.pi/agent/skills/easyresearch`）与 Antigravity（`~/.gemini/config/skills/easyresearch`）创建指向 `~/.agents/skills/easyresearch` 的软链；Codex 直接读取 `~/.agents/skills`，旧版若不识别再链接到 `~/.codex/skills/easyresearch`。

## 离线验收

父仓库提供研究技能退化场景的离线 fixture（单轨失败仍出报告、预算耗尽保留已核验结论、引用不伪造），详见 [bench/research/README.md](../bench/research/README.md)：

```bash
# 在 easy_ai 根目录执行
.venv/bin/python -m pytest bench/test_research.py
.venv/bin/python bench/research/check_fixture.py /path/to/report.md
```

离线 fixture 校验报告与证据契约，不替代真实模型盲评。

## 来源与许可

- **上游来源**：改写并通用化自 Google Gemini demolab 的 [`skills/deep-research/SKILL.md`](https://github.com/google-gemini/demolab/blob/main/skills/deep-research/SKILL.md)。
- **上游评测声明**：上游 [demolab README](https://github.com/google-gemini/demolab#readme) 报告在 Gemini 4 模型的数百次盲评中，评委超过 90% 更偏好启用该技能的输出。该结果是上游对其原始技能的实测，EasyResearch 本地未复测，不作为本地质量保证。
- **许可协议**：沿用上游 **Apache-2.0** 协议（见仓库根目录 [LICENSE](../LICENSE)、技能目录 `LICENSE`（安装形态下随技能分发）与 `SKILL.md` frontmatter `license: Apache-2.0`）；本技能在其五步框架基础上做了中文化、跨宿主通用化、写边界/防注入约束、重试口径与精炼回传表等改写增强。
