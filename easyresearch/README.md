# EasyResearch

面向复杂主题的多代理并行深度调研技能，适用于宽泛综述、多角度调查与深度横向对比（简单事实查询或日常编码直接处理即可）。

## 安装

安装器会将 `SKILL.md` 与 `LICENSE` 部署到共享的 `~/.agents/skills/easyresearch`；DSH 与 OpenCode 直接读共享根，Antigravity 另由安装器按 manifest 链接到 `~/.gemini/config/skills/easyresearch`。三宿主均可用。

当前没有离线行为验收；门禁只校验技能文本约束。

### 本地安装

```bash
# 在 easy_ai 仓库根目录执行
python3 scripts/install.py --skills --apply
```

## 使用

DSH 下可用 `/easyresearch <主题>` 显式调用，也支持自然语言触发；Antigravity 与 OpenCode 按各自宿主方式加载与触发。调研子代理按宿主路由（DSH/OpenCode 用 `subagent`；Antigravity 用 `invoke_subagent` 的通用/可用子代理，不使用 `easydev-<role>` 专属代理）新开上下文并发派发，检索使用 `web_search` / `web_fetch`。若宿主没有可用子代理或无外网，暂停说明受阻并等用户明确授权；获授权后才可主会话顺序检索并标明受限，不自动降级。

## 核心流程

完整规程见 `SKILL.md`：

1. **定向与拆解**：陌生/强时效主题先摸底并锚定日期，拆为 3–5 个互不重叠子问题（慢速模型收紧为 2–3 个）。
2. **并行采集**：并发派发调研子代理（禁改项目代码/装依赖），每轨上限 12 步（搜索、整页抓取与工具调用各计 1 步，重试计入），按 `claim | 来源URL | 原文摘录/数值 | 置信度` 回传。
3. **一手证据**：优先核验官方文档、论文、公告与源码，触及预算立即停止并返回已核验结论与缺口；多源冲突按「一手优先 → 时效更新 → 口径可比」裁决。
4. **收敛与核查**：单轨失败至多重试 1 次、不阻塞整体；至多 1 轮定向补查；高风险/数据密集报告另派 1 个独立核查子代理（新开上下文、仅传证据包，同受 12 步上限）。
5. **综合交付**：优先写用户指定路径或宿主显式提供的产物目录，不可用时直接输出并说明未落盘；含 2 句话摘要、内联引用与「未决与局限」小节。

## 来源与许可

- 改写自 Google Gemini demolab 的 `skills/deep-research/SKILL.md`（上游 README 报告在 Gemini 4 盲评中偏好率 >90%；EasyResearch 本地未复测）。
- 沿用 **Apache-2.0** 协议，见根目录 `LICENSE`。
