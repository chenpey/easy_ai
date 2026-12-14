import { execFileSync } from "node:child_process";
import { homedir } from "node:os";
import { join } from "node:path";

interface ToolCallEvent {
  toolName?: string;
  input?: Record<string, unknown>;
}

interface ExtensionContext {
  cwd?: string;
  hasUI?: boolean;
  ui?: {
    confirm(title: string, message: string): Promise<boolean>;
  };
}

interface ExtensionAPI {
  on(
    event: "tool_call",
    handler: (
      event: ToolCallEvent,
      ctx: ExtensionContext,
    ) => Promise<{ block: boolean; reason: string } | void>,
  ): void;
}

const CHECK_SCRIPT = join(homedir(), ".config", "agent-hooks", "check_command.py");
const GUARDED_TOOLS = new Set(["bash", "write", "edit"]);

// 与 check_command.py 的 SENSITIVE_DIR_RE 保持同一组凭据路径；尾部多一个 `\.`
// 以覆盖 `~/.npmrc.bak` 这类派生目标（Python 侧用 `\b`）。
const SENSITIVE_PATH_RE =
  /(?:^|[\\/])\.(?:ssh|aws|gnupg|netrc|docker|kube|git-credentials|npmrc|pypirc|config[\\/](?:gh|gcloud))(?:[\\/]|$|\.)/;
const ENV_PATH_RE = /(?:^|[\\/])\.env(?:\.(?!example$|sample$|template$|dist$)[\w.-]+)?$/;

// 快速预筛：这些标记是 check_command.py SECRET_PATTERNS 的必备子串。
// 新增密钥模式时必须同步补标记，否则预筛会放行本该冷启动扫描的写入。
const SECRET_MARKERS: Array<{ text: string; ci?: boolean }> = [
  { text: "PRIVATE KEY" },
  { text: "AKIA" },
  { text: "ghp_" },
  { text: "gho_" },
  { text: "ghu_" },
  { text: "ghs_" },
  { text: "ghr_" },
  { text: "github_pat_" },
  { text: "sk_live_" },
  { text: "sk_test_" },
  { text: "sk-" },
  { text: "xoxb-" },
  { text: "xoxp-" },
  { text: "AIza" },
  { text: "postgres://" },
  { text: "postgresql://" },
  { text: "mysql://" },
  { text: "mariadb://" },
  { text: "mongodb://" },
  { text: "mongodb+srv://" },
  { text: "redis://" },
  { text: "amqp://" },
  { text: "mssql://" },
  { text: "eyJ" },
  { text: "bearer", ci: true },
  { text: "password", ci: true },
  { text: "passwd", ci: true },
  { text: "secret", ci: true },
  { text: "token", ci: true },
  { text: "api_key", ci: true },
  { text: "api-key", ci: true },
  { text: "apikey", ci: true },
  { text: "access_key", ci: true },
  { text: "access-key", ci: true },
  { text: "accesskey", ci: true },
  { text: "private_key", ci: true },
  { text: "private-key", ci: true },
  { text: "privatekey", ci: true },
];

function writeTexts(input: Record<string, unknown>): { path: string; texts: string[] } {
  const path = String(input.path ?? input.Path ?? input.TargetFile ?? "");
  const texts: string[] = [];
  for (const key of ["content", "Content", "newText", "ReplacementContent", "Replacement", "CodeContent"]) {
    const value = input[key];
    if (typeof value === "string") {
      texts.push(value);
    }
  }
  for (const key of ["edits", "ReplacementChunks"]) {
    const chunks = input[key];
    if (!Array.isArray(chunks)) {
      continue;
    }
    for (const item of chunks) {
      if (!item || typeof item !== "object") {
        continue;
      }
      const record = item as Record<string, unknown>;
      for (const subKey of ["newText", "ReplacementContent"]) {
        if (typeof record[subKey] === "string") {
          texts.push(record[subKey] as string);
        }
      }
    }
  }
  return { path, texts };
}

function canSkipPython(path: string, texts: string[]): boolean {
  if (SENSITIVE_PATH_RE.test(path) || ENV_PATH_RE.test(path)) {
    return false;
  }
  for (const text of texts) {
    const lower = text.toLowerCase();
    for (const marker of SECRET_MARKERS) {
      if ((marker.ci ? lower : text).includes(marker.ci ? marker.text.toLowerCase() : marker.text)) {
        return false;
      }
    }
  }
  return true;
}

export default function (pi: ExtensionAPI) {
  pi.on("tool_call", async (event, ctx) => {
    if (!event.toolName || !GUARDED_TOOLS.has(event.toolName)) {
      return;
    }

    // 普通写/改且无密钥标记时不冷启动 python；命中敏感路径或标记才交给共享守卫。
    if (event.toolName === "write" || event.toolName === "edit") {
      const { path, texts } = writeTexts(event.input ?? {});
      if (canSkipPython(path, texts)) {
        return;
      }
    }

    let rawOut = "";
    try {
      rawOut = execFileSync(
        "python3",
        [CHECK_SCRIPT, "--mode", "json", "--host", "pi"],
        {
          input: JSON.stringify({
            toolName: event.toolName,
            input: event.input ?? {},
            cwd: ctx?.cwd ?? process.cwd(),
          }),
          encoding: "utf8",
          stdio: ["pipe", "pipe", "pipe"],
          timeout: 10_000,
        },
      ).trim();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      return {
        block: true,
        reason: `Hook 执行失败（fail-closed），已阻断工具调用：${msg}`,
      };
    }

    if (!rawOut) {
      return;
    }

    let decision = "";
    let reason = "";
    let fixedCommand = "";
    try {
      const parsed = JSON.parse(rawOut) as { decision?: string; reason?: string; fixed_command?: string };
      decision = parsed.decision ?? "";
      reason = parsed.reason ?? "";
      fixedCommand = parsed.fixed_command ?? "";
    } catch {
      return {
        block: true,
        reason: "Hook 输出非合法 JSON（fail-closed），已阻断工具调用。",
      };
    }

    // Python 侧已算好修复版命令：Pi 支持改写入参，直接回写后继续执行，不让模型重写一次。
    // 回写不了时按 fail-closed 阻断，不静默放行一条已被判定要修的命令。
    if (decision === "fix") {
      const input = event.input;
      if (fixedCommand && event.toolName === "bash" && input && typeof input.command === "string") {
        input.command = fixedCommand;
        return;
      }
      return { block: true, reason: reason || "Hook 给出的修复命令无法应用，已阻断工具调用。" };
    }

    if (decision === "deny") {
      return {
        block: true,
        reason: reason || "命令或写入内容违反安全/非交互规范。",
      };
    }

    if (decision === "force_ask") {
      if (ctx?.hasUI && ctx.ui?.confirm) {
        const approved = await ctx.ui.confirm("高风险操作确认", reason || "请确认是否继续执行。");
        if (approved) {
          return;
        }
      }
      return {
        block: true,
        reason: reason || "高风险操作未获用户确认，已阻断。",
      };
    }
  });
}
