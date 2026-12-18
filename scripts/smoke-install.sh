#!/usr/bin/env bash
# 安装契约冒烟测试：按 README 远程安装提示词规范校验运行时文件集落盘契约，
# 覆盖运行时文件集完整性（含 scripts/ 账本 CLI）、维护文件隔离边界、版本一致性、备份隔离与专用目录软链契约。
# 用法：bash scripts/smoke-install.sh
#   SMOKE_TMP=<一次性目录>  指定测试用 HOME；脚本不会删除调用方指定的目录，需自行清理。
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="python3"
if [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
fi
if ! "$PYTHON_BIN" -c 'import yaml' </dev/null >/dev/null 2>&1; then
  echo "Error: 缺少 PyYAML，请先安装：$PYTHON_BIN -m pip install pyyaml" >&2
  exit 1
fi

if [ -n "${SMOKE_TMP:-}" ]; then
  TMP_HOME="$SMOKE_TMP"
  mkdir -p "$TMP_HOME"
  cleanup() { :; }   # 调用方指定的目录不擅自删除
else
  TMP_HOME="$(mktemp -d "${TMPDIR:-/tmp}/easy_ai_smoke.XXXXXX")"
  cleanup() { rm -rf "$TMP_HOME"; }
fi
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

pass() {
  echo "  OK: $*"
}

perm_of() {
  python3 - "$1" <<'PY'
import os
import stat
import sys
print(oct(stat.S_IMODE(os.stat(sys.argv[1]).st_mode))[2:])
PY
}

assert_perm_755() {
  local target="$1"
  [ -e "$target" ] || fail "$target 不存在"
  [ "$(perm_of "$target")" = "755" ] || fail "$target 权限为 $(perm_of "$target")，预期 755"
  pass "$target 权限 755"
}

assert_no_stage_residue() {
  local leftovers=() list
  list="$(mktemp "${TMPDIR:-/tmp}/smoke-residue.XXXXXX")"
  # find 的退出状态不能在进程替换里取到；先落文件再判断，遍历失败不能当成“无残留”。
  if ! find "$TMP_HOME" -name '.stage.*' -o -name '.stage_*' >"$list" 2>/dev/null; then
    rm -f "$list"
    fail "暂存残留检查失败：无法完整遍历 $TMP_HOME"
  fi
  while IFS= read -r path; do
    leftovers+=("$path")
  done <"$list"
  rm -f "$list"
  [ "${#leftovers[@]}" -eq 0 ] || fail "存在暂存目录残留：${leftovers[*]}"
  pass "无暂存目录残留"
}

# 辅助函数：模拟 Agent 按 README 提示词落盘运行时文件集
install_runtime_fileset() {
  local skill_name="$1"
  local src_dir="$ROOT_DIR/$skill_name"
  local dest_dir="$TMP_HOME/.agents/skills/$skill_name"
  mkdir -p "$dest_dir"
  chmod 755 "$dest_dir"
  cp "$src_dir/SKILL.md" "$dest_dir/SKILL.md"
  cp -R "$src_dir/references" "$dest_dir/references"
  cp -R "$src_dir/scripts" "$dest_dir/scripts"
}

echo "=== 场景 1：easydev 运行时文件集安装契约（SKILL.md + references/ + scripts/） ==="
DEV_SRC="$ROOT_DIR/easydev"
DEV_DEST="$TMP_HOME/.agents/skills/easydev"
install_runtime_fileset "easydev"

[ -f "$DEV_DEST/SKILL.md" ] || fail "easydev 未安装 SKILL.md"
[ -d "$DEV_DEST/references" ] || fail "easydev 未安装 references/"
[ -f "$DEV_DEST/scripts/ledger.py" ] || fail "easydev 未安装 scripts/ledger.py"
[ ! -e "$DEV_DEST/tests" ] && [ ! -e "$DEV_DEST/CHANGELOG.md" ] && [ ! -e "$DEV_DEST/README.md" ] || fail "easydev 安装了运行时不需要的维护文件"

DEV_SRC_REFS=$(ls "$DEV_SRC/references"/*.md | wc -l | tr -d ' ')
DEV_DEST_REFS=$(ls "$DEV_DEST/references"/*.md | wc -l | tr -d ' ')
[ "$DEV_SRC_REFS" = "$DEV_DEST_REFS" ] || fail "easydev references 数量不一致：$DEV_DEST_REFS != $DEV_SRC_REFS"

grep -q '^name: easydev$' "$DEV_DEST/SKILL.md" || fail "easydev SKILL.md 的 frontmatter name 不是 easydev"
DEV_VERSION="$("$PYTHON_BIN" "$ROOT_DIR/scripts/skill_version.py" "$DEV_DEST/SKILL.md")" || fail "无法从 easydev SKILL.md 提取 metadata.version"
grep -q "当前版本：\`$DEV_VERSION\`" "$DEV_SRC/README.md" || fail "easydev SKILL.md 版本 $DEV_VERSION 与 README 不一致"

assert_perm_755 "$DEV_DEST"
assert_no_stage_residue
pass "easydev 全新安装契约与隔离边界通过"

echo "=== 场景 2：更新时备份位于 skills 目录之外 ==="
mkdir -p "$TMP_HOME/.agents/backups"
BAK_DEST="$TMP_HOME/.agents/backups/easydev.$(date +%s)"
cp -R "$DEV_DEST" "$BAK_DEST"
case "$BAK_DEST" in
  "$TMP_HOME/.agents/skills/"*) fail "备份位于 skills 目录内：$BAK_DEST" ;;
esac
[ -f "$BAK_DEST/SKILL.md" ] || fail "备份不完整"
pass "备份位于 skills 目录之外：${BAK_DEST#"$TMP_HOME"/}"

echo "=== 场景 3：专用目录软链接映射与有效性 ==="
# 目录清单与 scripts/sync-manifest.json 的 skills.easydev.links（pi、antigravity）对齐；改清单时同步此处。
for parent in "$TMP_HOME/.pi/agent/skills" "$TMP_HOME/.gemini/config/skills"; do
  mkdir -p "$parent"
  dest="$parent/easydev"
  ln -s "$DEV_DEST" "$dest"
  [ -L "$dest" ] || fail "软链接创建失败: $dest"
  [ -f "$dest/SKILL.md" ] || fail "软链接目标无效: $dest/SKILL.md"
  pass "宿主专用目录软链接有效: ${dest#"$TMP_HOME"/}"
done

echo "=== 场景 4：skills 根目录无多余残留 ==="
ENTRIES=$(ls -A "$TMP_HOME/.agents/skills" | sort | tr '\n' ' ')
[ "$ENTRIES" = "easydev " ] || fail "skills 根目录内容异常：$ENTRIES"
assert_no_stage_residue
pass "skills 根目录无多余残留"

echo "=== 场景 5：README 远程安装提示词完整性检查 ==="
readme="$ROOT_DIR/easydev/README.md"
grep -q "请安装或更新 Easy" "$readme" || fail "$readme 缺少远程安装提示词"
grep -q "https://github.com/chenpey/easy_ai/tree/main/easydev" "$readme" || fail "$readme 缺少远程仓库 URL"
grep -q "~/.agents/skills/easydev" "$readme" || fail "$readme 缺少标准安装路径"
pass "easydev README 远程安装提示词契约完整"

echo "=== 场景 6：安装器 --skills 契约（声明式清单、备份与核对） ==="
INSTALL_HOME="$TMP_HOME/install-home"
mkdir -p "$INSTALL_HOME/.pi"
HOME="$INSTALL_HOME" "$PYTHON_BIN" "$ROOT_DIR/scripts/install.py" --skills --apply >"$TMP_HOME/install.log" 2>&1 || fail "安装器 --skills 失败：$(cat "$TMP_HOME/install.log")"
[ -f "$INSTALL_HOME/.agents/skills/easydev/scripts/ledger.py" ] || fail "安装器未落盘 easydev/scripts/ledger.py"
[ -L "$INSTALL_HOME/.pi/agent/skills/easydev" ] || fail "安装器未创建 pi 技能软链"
[ -f "$INSTALL_HOME/.agents/skills/easyresearch/SKILL.md" ] || fail "安装器未落盘 easyresearch/SKILL.md"
[ -f "$INSTALL_HOME/.agents/skills/easyresearch/LICENSE" ] || fail "安装器未落盘 easyresearch/LICENSE"
[ -f "$INSTALL_HOME/.agents/skills/easyresearch/references/host-adaptation.md" ] || fail "安装器未落盘 easyresearch/references/host-adaptation.md"
[ ! -e "$INSTALL_HOME/.agents/skills/easyresearch/README.md" ] || fail "安装器错误落盘了 easyresearch/README.md"
[ -L "$INSTALL_HOME/.pi/agent/skills/easyresearch" ] || fail "安装器未创建 easyresearch pi 技能软链"
[ -f "$INSTALL_HOME/.agents/skills/easyagy/SKILL.md" ] || fail "安装器未落盘 easyagy/SKILL.md"
[ -f "$INSTALL_HOME/.agents/skills/easyagy/scripts/agy_run.py" ] || fail "安装器未落盘 easyagy/scripts/agy_run.py"
[ -f "$INSTALL_HOME/.agents/skills/easyagy/assets/review.schema.json" ] || fail "安装器未落盘 easyagy/assets/review.schema.json"
[ ! -e "$INSTALL_HOME/.agents/skills/easyagy/README.md" ] || fail "安装器错误落盘了 easyagy/README.md"
[ ! -e "$INSTALL_HOME/.agents/skills/easyagy/tests" ] || fail "安装器错误落盘了 easyagy/tests"
[ -L "$INSTALL_HOME/.pi/agent/skills/easyagy" ] || fail "安装器未创建 easyagy pi 技能软链"
HOME="$INSTALL_HOME" "$PYTHON_BIN" "$ROOT_DIR/scripts/install.py" --skills --check >"$TMP_HOME/install-check.log" 2>&1 || fail "安装器 --check 未通过：$(cat "$TMP_HOME/install-check.log")"
[ -d "$INSTALL_HOME/.config/agent-rules/.backups" ] || fail "安装器未创建备份目录"
pass "安装器 --skills 落盘、软链与 --check 核对通过"

echo "=== 安装契约冒烟测试全部通过 ==="
