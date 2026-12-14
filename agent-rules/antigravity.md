---
trigger: always_on
description: "Antigravity 宿主工具语义：并发与轮询、上下文读取上限、终端沙箱与临时目录、回复链接格式。"
---

# Antigravity 宿主适配规则

本文件仅补充 `~/.config/agent-rules/AGENTS.md` 未覆盖的 Antigravity 工具语义。

## 1. 往返与并发
- 减少无效工具轮；写操作（`write_file`/`edit_file`）与同文件多处修改串行，紧邻改动合并为单次 `edit_file`；多个独立子代理同轮并发发起。
- `run_command` 每次在独立 shell 执行（`cd` 与环境变量不跨调用保留），有依赖的连续命令合并执行（如 `cd pkg && npm test`）。
- 异步任务与子代理（`invoke_subagent`、`schedule`、后台 `run_command`）自动唤醒，**严禁轮询**或用 shell `sleep` 等待。

## 2. 上下文读取
- 大文件用 `read_file` 的 `StartLine`/`EndLine` 分段读，截断时用 `ByteOffset` 补读；大范围只读探索优先委派 `research` 子代理只回传结论。
- 长编码会话避免主会话直接读图片（委派子代理回传纯文本结论，防 Prompt Cache 失效）；用户切无关新任务时可末尾一句建议 `/compact`。

## 3. 沙箱、临时目录与文件引用
- 读写工作区外文件优先用 `read_file`/`write_file`/`edit_file` 触发授权提示，不用 shell 子进程试探。
- 临时文件放会话 `<appDataDir>/brain/<conversation-id>/scratch/`（不写 `/tmp` 或桌面）；敏感快照放 `0700`/`0600` 私有目录，禁入 artifact 目录。
- 回复中提及文件与代码符号须附 `file://` 链接（如 `[name](file:///abs/path#L10-L20)`）。
