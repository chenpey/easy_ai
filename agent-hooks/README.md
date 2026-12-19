# Hooks 与守卫

`scripts/install.py` 只把 `check_command.py` 与 `codebase_map.py` 复制到 `~/.config/agent-hooks/`，**不会创建或修改任何宿主的 hooks 配置**，也不会在 `~/.gemini/config/hooks.json` 中注册 hook。下面的注册需要你按需手动完成。

## Antigravity

Antigravity 的全局 hooks 文件是 `~/.gemini/config/hooks.json`。下面是在本机验证过的 `PreToolUse` 示例：只匹配 `run_command`、`write_file`、`edit_file` 三个事件，命令带 `--mode json --host antigravity`，`timeout` 为 10 秒。`--host` 为兼容已有配置保留（默认 `dsh`），当前按载荷形状解析/忽略该值；示例显式写 `antigravity` 不是生效前提。

```json
{
  "enforce-noninteractive-stdin": {
    "PreToolUse": [
      {
        "matcher": "run_command",
        "hooks": [
          {
            "type": "command",
            "command": "python3 ~/.config/agent-hooks/check_command.py --mode json --host antigravity",
            "timeout": 10
          }
        ]
      },
      {
        "matcher": "write_file",
        "hooks": [
          {
            "type": "command",
            "command": "python3 ~/.config/agent-hooks/check_command.py --mode json --host antigravity",
            "timeout": 10
          }
        ]
      },
      {
        "matcher": "edit_file",
        "hooks": [
          {
            "type": "command",
            "command": "python3 ~/.config/agent-hooks/check_command.py --mode json --host antigravity",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

钩子从 stdin 读取 JSON，向 stdout 输出 decision（如 `force_ask`、`deny`）；允许时 stdout 可以为空（不会输出 `allow`）。旧的 matcher（如 `write_to_file`、`replace_file_content`、`multi_replace_file_content`）可以留在配置中，但不再匹配上述事件。`--host` 可取 `dsh|antigravity|opencode`，默认 `dsh`，仅为兼容已有配置保留；当前按载荷形状解析/忽略该值（不按 host 分流）。

## DSH 与 OpenCode

DSH 与 OpenCode 使用各自宿主的原生插件 / 权限机制，没有 `hooks.json` 形式的 `PreToolUse` 注册。本仓库**没有自动接入** DSH 或 OpenCode 的守卫扩展，也不宣称 `check_command.py` 已可作为它们的 hook 使用；需要接入时请按宿主官方文档自行编写插件或权限配置。
