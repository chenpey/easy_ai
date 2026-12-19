#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
PYTHON_BIN="python3"
if [ -x ".venv/bin/python" ]; then
  PYTHON_BIN=".venv/bin/python"
fi
if ! "$PYTHON_BIN" -c 'import yaml, pytest' </dev/null >/dev/null 2>&1; then
  echo "Error: 缺少 Python 依赖（PyYAML / pytest），请先安装：$PYTHON_BIN -m pip install pyyaml pytest" >&2
  exit 1
fi

echo "=== 1. 已跟踪与未跟踪文件行尾空白检查（不依赖提交深度） ==="
WS_PATHS=('*.md' '*.sh' '*.yml' '*.yaml' '*.json' '*.py' '*.ts' '*.js' '*.svg' '*.txt' '*.ini')
ws_status=0
ws_report="$(git grep --untracked -nI -E $'[ \t]+$' -- "${WS_PATHS[@]}")" || ws_status=$?
if [ "$ws_status" -gt 1 ]; then
  echo "Error: git grep 执行失败 (exit $ws_status)" >&2
  exit 1
fi
if [ -n "$ws_report" ]; then
  printf '%s\n' "$ws_report" >&2
  echo "Error: 上述行存在行尾空白" >&2
  exit 1
fi
git diff --check
echo "OK: 已跟踪文件与工作区均无行尾空白或冲突标记"

bash -n scripts/check.sh
PYTHONDONTWRITEBYTECODE=1 "$PYTHON_BIN" scripts/check_repo.py

if ! "$PYTHON_BIN" -I -S -c 'import sys; sys.path.insert(0, "scripts"); import models' </dev/null; then
  echo "Error: scripts/models.py 必须在 python -I -S（无第三方包）下可导入" >&2
  exit 1
fi
echo "OK: scripts/models.py 在 -I -S 下仅依赖标准库"

composed_tmp="$(mktemp "${TMPDIR:-/tmp}/agents-composed.XXXXXX")"
trap 'rm -f -- "$composed_tmp"' EXIT
"$PYTHON_BIN" scripts/install.py --compose > "$composed_tmp"
diff -u AGENTS.md "$composed_tmp"
rm -f -- "$composed_tmp"
trap - EXIT
echo "OK: AGENTS.md 与 agent-rules/base.md + profiles/default.md 合成结果一致"

echo "=== 10. Agent Hooks、账本、安装器、easyagy、easydev 与基准 CLI 测试 ==="
TEST_FILES=(
  agent-hooks/test_check_command.py
  agent-hooks/test_codebase_map.py
  scripts/test_ledger.py
  scripts/test_install.py
  bench/test_bench.py
  easyagy/tests/test_easyagy.py
  easydev/tests/test_skill_version.py
  easydev/tests/test_models_config.py
)
PYTHONDONTWRITEBYTECODE=1 "$PYTHON_BIN" scripts/check_repo.py --check-tests "${TEST_FILES[@]}"
PYTHONDONTWRITEBYTECODE=1 "$PYTHON_BIN" -m pytest "${TEST_FILES[@]}" </dev/null

echo "=== 全部自动化门禁检查通过 ==="
