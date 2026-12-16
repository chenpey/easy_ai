# 宿主适配与派发细节

`SKILL.md` 已自包含预算、回传表、重试与落盘硬约束；本页只补宿主工具映射、目录差异与派发槽位。

## 宿主能力映射

| 宿主 | 并发调研轨道 | 整页/动态页面读取 | 降级与宿主目录 |
| --- | --- | --- | --- |
| Antigravity | 宿主提供 `research` 子代理时并发派发；否则主会话顺序检索 | 优先 `browser`；否则宿主网页读取工具 | 无内置子代理或工具受限时回退主会话顺序检索；仅在系统提示显式给出 `Artifact Directory Path` 时使用该目录，不猜 `<appDataDir>/brain/...`、`/tmp` 或项目目录 |
| Pi | `subagent` 的 `researcher`（`web_search` / `fetch_content` / `source_check`）；`scout` 仅用于代码库侦察，无网页工具 | `fetch_content` 或浏览器工具 | 无子代理扩展时在主会话按拆解维度顺序执行；`researcher` 带 `write` 不等于可写项目，只写临时调研目录或自身产物 |
| DSH | 原生 `subagent`（新开上下文）并发派发，完成通知或 `wait_agent` 收结果 | `web_search` / `web_fetch` | 无子代理或无外网时回退主会话顺序检索并标明局限；直接读取 `~/.agents/skills`，无需额外软链 |
| Codex / 其他宿主 | 宿主原生调研子代理 | 宿主网页抓取或浏览器工具 | 不支持子代理或无外网时按本地资料或顺序检索并标明局限；Codex 读取 `~/.agents/skills`（官方 USER scope，支持软链技能目录；本机 0.177.4 实测），无需额外软链 |

**Pi 并发**：只用单次 `subagent`（`workflow:"parallel"` + `args.tasks`，或 `workflow:true` 配同回复 js workflow 块/`workflow:"./x.js"`）；同轮多个执行型调用被前台单派发守卫拒绝，`args` 总 JSON ≤16 KiB，超限将共享 brief 落盘或改脚本文件；不设 `async:false`。

## 派发槽位模板

调研子代理：`角度与子问题：…；时间范围与当前日期：…；来源范围：…；预算与回传：按 SKILL.md 第 2 步执行；写边界：仅临时调研目录或自身产物。`

独立核查子代理：新开上下文，仅传证据包（claim、来源 URL、摘录），不传主代理结论与置信度；`核查对象：…；范围与预算：按 SKILL.md 第 4 步执行；只回传核验结论与未决冲突。`
