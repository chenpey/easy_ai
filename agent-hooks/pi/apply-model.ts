import { lstatSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

// 让独立运行的 pi 遵循 easydev 用户级 models.json 的 developer 角色（模型与思考深度）。
// 只在 reason 为 startup/new 时生效：resume/fork/reload 沿用会话已锁定的模型；命令行显式
// --model/-m 与 --thinking 一律不覆盖；委派子会话（session header 带 parentSession，如同进程
// 创建的 pi-subagents 子会话）由调用方指定角色模型与档位，一律不覆盖。
// 校验范围小于 scripts/models.py（只做软链/大小/JSON/
// 基础结构），结构不符时静默跳过；scripts/models.py 则整体拒绝。
// model 值按 pi 注册表解析（provider 与 model id 都可能自带 "/"），解析不唯一时不猜、保留原模型。
const MAX_CONFIG_BYTES = 512 * 1024;
const THINKING_LEVELS = new Set(["off", "minimal", "low", "medium", "high", "xhigh", "max"]);

interface SessionStartEvent {
  reason?: string;
}

interface RegisteredModel {
  provider: string;
  id: string;
}

interface ExtensionContext {
  modelRegistry?: { getAll(): readonly RegisteredModel[] };
  ui?: { notify(message: string, level?: string): void };
  sessionManager?: { getHeader?: () => { parentSession?: string } | null };
}

interface ExtensionAPI {
  on(
    event: "session_start",
    handler: (event: SessionStartEvent, ctx: ExtensionContext) => Promise<void>,
  ): void;
  setModel(model: unknown): Promise<boolean>;
  setThinkingLevel(level: string): void;
}

function asRecord(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

// 注册表里 provider id 和 model id 都可能含 "/"（如 provider `magpie` 下就有 id
// `opendesign/deepseek-v4.1-flash`），所以不能按首个 "/" 切分。顺序与 pi 解析 --model 一致：
// 先按最长的已注册 provider 拼出 "provider/id" 精确命中，再退化为整串即某个模型的 id。
function resolveRegisteredModel(
  models: readonly RegisteredModel[],
  text: string,
): RegisteredModel | undefined {
  const lower = text.toLowerCase();
  let byProvider: RegisteredModel | undefined;
  let bestProviderLength = 0;
  for (const entry of models) {
    const length = entry.provider.trim().length;
    if (length <= bestProviderLength) {
      continue;
    }
    if (`${entry.provider}/${entry.id}`.toLowerCase() === lower) {
      byProvider = entry;
      bestProviderLength = length;
    }
  }
  if (byProvider !== undefined) {
    return byProvider;
  }
  const byId = models.filter((entry) => entry.id.toLowerCase() === lower);
  return byId.length === 1 ? byId[0] : undefined;
}

export default function (pi: ExtensionAPI) {
  pi.on("session_start", async (event, ctx) => {
    if (event.reason !== "startup" && event.reason !== "new") {
      return;
    }
    // 委派子会话（parentSession 非空）已由调用方选好角色模型；同进程创建时 argv 里没有
    // --model，只能靠 session header 识别，否则会把 reviewer/designer 覆盖成 developer。
    if (ctx.sessionManager?.getHeader?.()?.parentSession) {
      return;
    }
    const argv = process.argv;
    if (argv.some((arg) => /^(--model|-m)(=|$)/.test(arg))) {
      return;
    }
    const thinkingGiven = argv.some((arg) => /^--thinking(=|$)/.test(arg));

    const warn = (message: string) => {
      console.error(`[apply-model] ${message}`);
      ctx.ui?.notify(message, "warning");
    };

    const configPath = join(homedir(), ".config", "easydev", "models.json");

    let raw: string;
    try {
      const info = lstatSync(configPath);
      if (!info.isFile() || info.isSymbolicLink()) {
        warn(`用户级 models.json 不是普通文件，已跳过: ${configPath}`);
        return;
      }
      if (info.size > MAX_CONFIG_BYTES) {
        warn(`用户级 models.json 超过 512 KiB，已跳过: ${configPath}`);
        return;
      }
      raw = readFileSync(configPath, "utf8");
    } catch (error) {
      if ((error as { code?: string }).code !== "ENOENT") {
        warn(`用户级 models.json 不可读，已跳过: ${configPath}`);
      }
      return;
    }

    let config: unknown;
    try {
      config = JSON.parse(raw);
    } catch {
      warn(`用户级 models.json 不是合法 JSON，已跳过: ${configPath}`);
      return;
    }
    const root = asRecord(config);
    if (root === null) {
      warn(`用户级 models.json 顶层不是对象，已跳过: ${configPath}`);
      return;
    }

    const developer = asRecord(root.developer) ?? {};

    const model = developer.model;
    if (typeof model === "string" && model !== "inherit") {
      if (model.startsWith("easyagy/")) {
        // 整份配置在 scripts/models.py 已属无效：不注入任何部分（含 reasoning_effort），保留原模型。
        warn("models.json 的 developer.model 不能使用 easyagy/（仅 reviewer/designer 可走只读 easyagy 驱动），保留原模型");
        return;
      }
      const found = ctx.modelRegistry === undefined
        ? undefined
        : resolveRegisteredModel(ctx.modelRegistry.getAll(), model);
      if (found === undefined) {
        warn(`models.json 解析出的模型未在当前 pi 注册，保留原模型: ${model}`);
      } else if (!(await pi.setModel(found))) {
        warn(`pi 未配置该模型的凭证，保留原模型: ${model}`);
      }
    }

    const effort = developer.reasoning_effort;
    if (!thinkingGiven && typeof effort === "string" && effort !== "inherit") {
      if (THINKING_LEVELS.has(effort)) {
        pi.setThinkingLevel(effort);
      } else {
        warn(`models.json 的 reasoning_effort 不在 Pi 允许档位内: ${effort}`);
      }
    }
  });
}
