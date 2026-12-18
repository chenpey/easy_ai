#!/usr/bin/env bash
set -euo pipefail

# 规则同步薄引导：本地仓库直接用 scripts/install.py；管道执行时拉取安装器与清单，
# 由安装器负责 DSH 规则入口、备份与原子替换。职责边界：不安装技能、不提交、不提权。
BASE="${EASY_AI_RAW_BASE:-https://raw.githubusercontent.com/chenpey/easy_ai/main}"
MODE="--check"
if [ "$#" -gt 0 ]; then
  case "$1" in
    --check|--apply) MODE="$1"; shift ;;
    *) echo "Usage: $0 [--check|--apply] [install.py 参数]" >&2; exit 2 ;;
  esac
fi

SCRIPT_SOURCE="${BASH_SOURCE[0]:-}"
if [ -n "$SCRIPT_SOURCE" ]; then
  ROOT_DIR="$(cd "$(dirname "$SCRIPT_SOURCE")/.." 2>/dev/null && pwd || true)"
  if [ -n "$ROOT_DIR" ] && [ -f "$ROOT_DIR/scripts/install.py" ] && [ -f "$ROOT_DIR/scripts/sync-manifest.json" ]; then
    exec python3 "$ROOT_DIR/scripts/install.py" --rules --source-root "$ROOT_DIR" "$MODE" "$@"
  fi
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/easy_ai_rules.XXXXXX")"
trap 'rm -rf -- "$TMP_DIR"' EXIT

download() {
  local url="$1" dest="$2"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL --max-time 30 "$url" -o "$dest"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$dest" -T 30 "$url"
  else
    echo "Error: 需要 curl 或 wget 从远端下载规则" >&2
    exit 1
  fi
}

mkdir -p "$TMP_DIR"
download "$BASE/scripts/install.py" "$TMP_DIR/install.py"
download "$BASE/scripts/sync-manifest.json" "$TMP_DIR/sync-manifest.json"
python3 "$TMP_DIR/install.py" --rules --source-root "$TMP_DIR" --remote-base "$BASE" "$MODE" "$@"
