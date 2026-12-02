---
trigger: always_on
description: "Antigravity 宿主工具语义：并发与轮询、上下文读取上限、终端沙箱与工作区外访问、临时产物位置、回复链接格式。"
---

# Antigravity 宿主适配规则

通用底线（正确性优先、暂停与确认、沙箱、安全与不可信内容、Git 与提交、最终回复最低要求）见 `~/.config/agent-rules/AGENTS.md`。本文件只放 Antigravity 特有、canonical 不覆盖的工具语义，不重复通用规则。

## 1. 往返与并发

- 每次模型调用都要重新支付首 token 延迟与完整上下文开销，纯工具轮占大头；不影响正确性的前提下减少往返。
- 写操作（`write_file`/`edit_file`）及同一文件的多处修改一律串行；同一文件紧邻的修改合并为单次 `edit_file`。
- `run_command` 每次调用都在独立的新 shell 会话中执行（`cd` 与环境变量不跨调用保留）；有上下文依赖的连续命令合并在同一条 `CommandLine` 中一次执行（如 `cd pkg && npm test`）。
- 异步任务与子代理（`invoke_subagent`、`schedule`、异步 `run_command`）具备响应式唤醒：启动后系统会通知结果，**严禁轮询**（不循环调用 `manage_task`/`manage_subagents`，也不用 shell `sleep` 等待）；后台 `run_command` 尚在运行时须等唤醒通知，避免重复发起。
- 独立只读调查（`Q≥2`），或过质量闸的独立写片与审查片（`W/Rev ≥ 2`），必须当轮在单次 `invoke_subagent` 调用中同批发起，禁止逐个串行调用（具体参数与隔离选项以宿主当前工具声明为准）；激活 `easydev` 时片数与隔离以该技能 `references/parallel.md`（并行执行）为准。

## 2. 上下文读取

- 大文件用 `read_file` 的 `StartLine`/`EndLine` 分段读取（单次上限 800 行或 46,080 字节），或先用 `rg` 与搜索工具定位行号；被截断时用 `ByteOffset` 针对性补读。
- 跨大量文件的探索性调研，或输出量大、结论可独立汇总的旁支排查（如长日志、依赖源码），在未激活明确限定子代理角色与分派门控的技能（如 easydev）时，优先委派只读 `research` 子代理，只把结论带回主会话；激活此类技能时按其角色与计量规则执行。
- 长会话中用户切到无关新任务时，可在回复末尾用一句话建议 `/compact` 或新开对话（必要时附简短交接摘要），不打断当前任务，每次切换最多提一次。
- 长编码会话避免在主会话直接读取图片或截图（防图片占用大量上下文、引发 Prompt Cache 失效与首 token 延迟激增）；UI 核查与视觉排查优先委派子代理查看并只回传纯文本结论（路径、选择器、数值、缺陷描述），激活明确限定子代理角色与分派门控的技能（如 easydev）时按其分派规程执行。

## 3. 终端沙箱与工作区外访问

- `run_command` 受终端沙箱与命令策略限制：受限模式下通过 shell 子进程（`cat`/`ls`/`python`）访问工作区外路径可能直接报 `Operation not permitted` 且不触发授权提示；需读写工作区外文件（如 `~/.gemini`）时优先用 `read_file`/`write_file`/`edit_file`（按 Non-Workspace File Access 策略提示授权），不用 shell 反复试探。
- 一次性调试脚本与临时测试数据（不含凭证）放在会话专属 `<appDataDir>/brain/<conversation-id>/scratch/`（无活跃工作区的新建项目放 `~/.gemini/antigravity/scratch/`），不写入 `/tmp`、`~/.gemini` 根目录或桌面；敏感基线快照除外，按安全规则放权限受控（`0700`/`0600`）的私有临时目录，不放进会被展示或同步的 artifact 目录。

## 4. 回复里的文件引用

- 提及文件与代码符号（函数、类、类型）时附 `file://` 可点击链接，如 `[filename](file:///abs/path/to/file#L10-L20)`。
