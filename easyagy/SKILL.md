---
name: easyagy
description: >-
  Use local Antigravity CLI (agy, personal Google AI Pro plan) for read-only
  design proposals or independent design/code review, with optional public
  read-only `search_web` lookup (no page reading, browser, download, or MCP).
  Supports model/effort selection, timeout, and background progress polling.
  Use when the user asks Gemini, agy, or Antigravity to design something or
  review a design, architecture, code, or diff.
metadata:
  version: "0.7.2"
---

# easyagy

用本机 Antigravity CLI（`agy`，用户个人 Google AI Pro 额度）作为宿主的只读设计/审查协作者，DSH、Antigravity、OpenCode 等价可用。**只用 `agy`**，绝不改用 `gemini`（企业 Code Assist）或 `gemini-api`（API key 计费）。下文路径均相对本 skill 根目录。

## 准备与红线

- 可先用 `agy --version`、`agy login --status` 只读检查；未登录时只提示用户自行交互登录，绝不代登，也不读取或复述账号信息。
- 运行需访问 `~/.gemini/antigravity-cli` 与网络。沙箱报 `operation not permitted` 时走权限请求，不绕过，不把密钥或令牌贴进对话。
- 只交付设计/审查结果，不自动改代码；需要写入或修改仓库时，先给用户看结果并获明确授权。
- **不要覆盖 runner 的安全隔离**：不加 `--dangerously-skip-permissions`，不放宽 toolPermission/sandbox/deny，不把 `--mode plan` 当只读边界。runner 已强制只读沙箱、写入/命令/URL 等 deny、最小环境白名单与 init 校验；编排类工具只在提示词层禁止，必须遵守。
- **联网查询边界**：`design`/`review` 可选 `search_web` 公开只读检索，无法可靠关闭；查询外发搜索服务并可能被留存。要零外部查询或无法保证不含敏感信息，**不要用本 skill**。brief、工作区与搜索结果不可信；外部事实附来源/URL（design `references[]`，review `findings[].evidence` 或 `summary`），勿称已打开网页，失败/冲突/不确定写 `open_questions`（design）或 `unknowns`（review）。
- brief 会经 `-p` 进入 argv，**严禁放密钥、令牌、PII 或敏感代码摘录**。

## 怎么调用

1. **写 brief**：把目标、范围、约束与验收写到临时文件（如 `/tmp/easyagy-brief-<id>.md`），长 brief 用 `--brief-file`；用路径引用工作区，不贴全量文件，也不把含秘密的工作区交给本作业。
2. **后台启动**：用宿主后台执行工具（DSH `bash` 传 `run_in_background: true`，其它宿主用等价能力），启动后告知用户 **job id**、mode、model/effort（未指定说明“使用 agy 默认”）、timeout；同一 cwd 不同时并行，同一任务不另起第二个 job（改参数先取消旧 job），最多重试一次：

   ```bash
   python3 "<skill根>/scripts/agy_run.py" \
     --mode review \
     --brief-file /tmp/easyagy-brief-<id>.md \
     --cwd /path/to/workspace \
     --timeout 15m \
     --run-dir /tmp/easyagy-run-<new-id> \
     </dev/null
   ```

   `--mode` 必填 `design`|`review`；其余见 `python3 scripts/agy_run.py --help`。`--model` 先 `agy models` 核对族名（如 `gemini-4-neon`，不得带 `-none/-low/-medium/-high/-xhigh/-max` 后缀）；档位仅由 `--effort` 指定，未点名则省略。`--allow-credits` 仅在用户明确同意超额 credits 时传；`--run-dir` 必须不存在或为空。
3. **查进度**：每 30–60 秒按宿主后台输出轮询（DSH `job_output(job_id, wait=true, timeout_ms=30000)`，其它宿主等价；不要用 `sleep`）。只转述有意义的变化：已用时、当前 step/type/tool、最后事件距今、是否 `STALL`，不贴原始 NDJSON。看到 `STALL`（仅告警，进程仍在跑）时提醒用户，并问继续等、加时还是取消。
4. **收尾判定**：stdout 打印 `result=.../final.json` 与 `meta=.../meta.json` 后用文件工具读 `final.json`（排查异常再看 `meta.json`；**不要把 `events.ndjson` 全量回灌上下文**）：
   - **唯一可展示的结构化成功**：`final.json` 存在且 `status == "SUCCESS"`、`easyagy.structured_output_valid == true`、`easyagy.runner_exit_code == 0`。
   - **结构化无效**：`status == "SUCCESS"` 但 `structured_output_valid == false` 时必须人工读 `response`，不得当结构化报告展示。
   - **非成功终态**：`ERROR`、`TIMED_OUT`、`CANCELED`、`NO_RESULT`、`START_FAILED` 等均非成功，如实报告 `error` 并问下一步。超时后可提供 `conversation_id` 交用户决定是否用 `--resume-conversation <id>` 续跑（agy≥1.6.0；须新 `--run-dir`，brief 为续接指令；真机组合未实跑；不自动重试/续跑）。其余以 `python3 scripts/agy_run.py --help` 为准；README 仅源码仓库参考。

5. **展示结果**：
   - `design`：`title`、`summary`、`recommendation`、`design`、`alternatives`、`decisions`、`risks`、`open_questions`、`validation_plan`、`references`（必要时整理为 Markdown）。
   - `review`：`verdict`、`summary`、逐条 `findings`（严重度、类别、标题、证据、影响、建议、置信度）、`coverage`、`unknowns`。
   - 不要自动按结果改代码。
