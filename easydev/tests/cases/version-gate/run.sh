#!/usr/bin/env bash
# 版本提取门禁用例：scripts/skill_version.py 是 check.sh 与 smoke-install.sh
# 共用的唯一提取实现（基于 PyYAML StrictLoader）。
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
EXTRACTOR="$ROOT_DIR/scripts/skill_version.py"
PYTHON_BIN="python3"
if [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
fi
if ! "$PYTHON_BIN" -c 'import yaml' </dev/null >/dev/null 2>&1; then
  echo "Error: 缺少 PyYAML，请先安装：$PYTHON_BIN -m pip install pyyaml" >&2
  exit 1
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/version-gate.XXXXXX")"
trap 'rm -rf "$TMP_DIR"' EXIT

FIXTURES="$TMP_DIR/fixtures"
mkdir -p "$FIXTURES"

cat > "$FIXTURES/valid.md" <<'YAML'
---
name: easydev
description: >-
  统一处理编码需求、功能实现与代码审查。
metadata:
  version: "0.14.5"
---
YAML

cat > "$FIXTURES/duplicate-version.md" <<'YAML'
---
name: easydev
description: >-
  统一处理编码需求、功能实现与代码审查。
metadata:
  version: "0.14.5"
  version: "0.14.4"
---
YAML

cat > "$FIXTURES/misplaced-version.md" <<'YAML'
---
name: easydev
description: >-
  统一处理编码需求、功能实现与代码审查。
metadata:
  category: skill
other:
  version: "9.9.9"
---
YAML

cat > "$FIXTURES/description-version.md" <<'YAML'
---
name: easydev
description: |-
  metadata 写法示例：
  version: 9.9.9
metadata:
  version: "0.14.5"
---
YAML

cat > "$FIXTURES/top-level-comment.md" <<'YAML'
---
# 顶层注释：不声明键，合法 YAML
name: easydev
description: >-
  统一处理编码需求、功能实现与代码审查。
metadata:
  version: "0.14.5"
---
YAML

cat > "$FIXTURES/value-comment.md" <<'YAML'
---
name: easydev
description: >-
  统一处理编码需求、功能实现与代码审查。
metadata:
  version: "0.14.5" # 行尾注释
---
YAML

cat > "$FIXTURES/commented-block.md" <<'YAML'
---
name: easydev
description: >- # 行尾注释不影响块标量
  metadata 写法示例：
  version: 9.9.9
metadata:
  version: "0.14.5"
---
YAML

cat > "$FIXTURES/description-only-version.md" <<'YAML'
---
name: easydev
description: |-
  metadata 写法示例：
  version: 9.9.9
metadata:
  category: skill
---
YAML

cat > "$FIXTURES/quoted-duplicate-version.md" <<'YAML'
---
name: easydev
description: >-
  统一处理编码需求、功能实现与代码审查。
metadata:
  "version": "0.14.5"
  version: "0.14.4"
---
YAML

cat > "$FIXTURES/escaped-duplicate-version.md" <<'YAML'
---
name: easydev
description: >-
  统一处理编码需求、功能实现与代码审查。
metadata:
  version: "0.14.5"
  "vers\u0069on": "0.14.4"
---
YAML

cat > "$FIXTURES/nested-quotes.md" <<'YAML'
---
name: easydev
description: >-
  统一处理编码需求、功能实现与代码审查。
metadata:
  version: "'0.14.5'"
---
YAML

cat > "$FIXTURES/unclosed-quote.md" <<'YAML'
---
name: easydev
description: >-
  统一处理编码需求、功能实现与代码审查。
metadata:
  version: "0.14.5
---
YAML

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

pass() {
  echo "  OK: $*"
}

expect_version() {
  local fixture="$1" expected="$2" output
  output="$("$PYTHON_BIN" "$EXTRACTOR" "$FIXTURES/$fixture" </dev/null)" \
    || fail "$fixture 应通过却被拒绝"
  [ "$output" = "$expected" ] \
    || fail "$fixture 提取版本为 $output，预期 $expected"
  pass "$fixture -> $expected"
}

expect_rejected() {
  local fixture="$1" message="$2" status=0
  "$PYTHON_BIN" "$EXTRACTOR" "$FIXTURES/$fixture" </dev/null > "$TMP_DIR/stdout" 2> "$TMP_DIR/stderr" || status=$?
  [ "$status" -ne 0 ] || fail "$fixture 未被拒绝（输出 $(cat "$TMP_DIR/stdout")）"
  grep -qE "$message" "$TMP_DIR/stderr" \
    || fail "$fixture 的错误信息缺少「$message」: $(cat "$TMP_DIR/stderr")"
  pass "$fixture 被拒绝"
}

echo "=== 版本提取门禁（PyYAML） ==="
expect_version valid.md 0.14.5
expect_version description-version.md 0.14.5
expect_version commented-block.md 0.14.5
expect_version top-level-comment.md 0.14.5
expect_version value-comment.md 0.14.5
expect_rejected duplicate-version.md "重复键"
expect_rejected misplaced-version.md "metadata"
expect_rejected description-only-version.md "metadata.version"
expect_rejected quoted-duplicate-version.md "重复键"
expect_rejected escaped-duplicate-version.md "重复键"
expect_rejected nested-quotes.md "不是合法 YAML|metadata.version"
expect_rejected unclosed-quote.md "不是合法 YAML|metadata.version"

echo "=== 版本提取门禁用例全部通过 ==="
