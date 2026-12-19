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
# 直接扫描已跟踪与未忽略的未跟踪文本文件：浅克隆（fetch-depth=1）或干净工作区都不会退化为空检查。
# 新增文件类型时同步补充扩展名，否则该类型不受门禁覆盖。
# *.patch 等格式文件含语义化行尾空格，不纳入扫描；两份 LICENSE 无扩展名，不在 WS_PATHS 覆盖范围，其内容完整性由 §7c 的官方 sha256 校验兜底。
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

echo "=== 2. SKILL.md 体量检查 ==="
# 体量上限包含 UTF-8 正文和 frontmatter，防止入口重新膨胀。
# Frontmatter 校验与版本提取在 §3 统一做一次（scripts/skill_version.py）。
EASYDEV_MAX_SIZE=4000
EASYAGY_MAX_SIZE=5300
EASYRESEARCH_MAX_SIZE=4096
for SKILL_FILE in */SKILL.md; do
  SKILL_NAME="${SKILL_FILE%/SKILL.md}"
  if [ ! -f "$SKILL_FILE" ]; then
    echo "Error: $SKILL_FILE 不存在" >&2
    exit 1
  fi
  SKILL_SIZE=$(tr -d '\r' < "$SKILL_FILE" | wc -c | tr -d ' ')
  case "$SKILL_NAME" in
    easydev) MAX_SIZE="$EASYDEV_MAX_SIZE" ;;
    easyagy) MAX_SIZE="$EASYAGY_MAX_SIZE" ;;
    easyresearch) MAX_SIZE="$EASYRESEARCH_MAX_SIZE" ;;
    *) MAX_SIZE=0 ;;
  esac
  if [ "$MAX_SIZE" -gt 0 ]; then
    echo "$SKILL_FILE 大小: $SKILL_SIZE 字节 (上限: $MAX_SIZE 字节)"
    if [ "$SKILL_SIZE" -gt "$MAX_SIZE" ]; then
      echo "Error: $SKILL_FILE 超过体量上限 ($SKILL_SIZE > $MAX_SIZE)" >&2
      exit 1
    fi
  else
    echo "Error: 未知技能目录 ${SKILL_NAME} 未设置体量上限" >&2
    exit 1
  fi
done

echo "=== 3. SKILL.md Frontmatter 校验与版本号跨文件一致性检查 ==="
PYTHONDONTWRITEBYTECODE=1 "$PYTHON_BIN" -c '
import glob, re, sys
from pathlib import Path

sys.path.insert(0, "scripts")
import skill_version

# 每份 SKILL.md 只解析一次：这里集中完成 frontmatter 校验并缓存 version，
# 下面按项目比对版本时直接复用；体量上限在 §2 的 shell 循环里检查。
skill_versions = {}
for skill_file in sorted(glob.glob("*/SKILL.md")):
    try:
        version, desc_len = skill_version.validate_skill(Path(skill_file))
    except (OSError, UnicodeError, skill_version.FrontmatterError) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)
    skill_versions[skill_file.split("/")[0]] = version
    print(f"description 长度: {desc_len} 字符 (上限 1024)")
    print(f"OK: {skill_file} frontmatter 校验通过")
    print(f"OK: {skill_file} metadata.version = {version} (scripts/skill_version.py)")

# 版本一致性按子项目分组校验：项目内部必须一致，跨项目不要求相同版本。
# SKILL.md 的版本来自上面 validate_skill 的缓存；不再用行首正则从全文猜第一个 version。
groups = {
    "easydev": {
        "root README": ("README.md", r"\|\s*\[EasyDev\]\(easydev/README\.md\)\s*\|\s*([0-9]+\.[0-9]+\.[0-9]+)\s*\|"),
        "SKILL.md": ("easydev/SKILL.md", None),
        "CHANGELOG.md": ("easydev/CHANGELOG.md", r"^##\s*([0-9]+\.[0-9]+\.[0-9]+)\s*更新说明"),
    },
    "easyagy": {
        "root README": ("README.md", r"\|\s*\[Easyagy\]\(easyagy/README\.md\)\s*\|\s*([0-9]+\.[0-9]+\.[0-9]+)\s*\|"),
        "SKILL.md": ("easyagy/SKILL.md", None),
    },
    "easyresearch": {
        "root README": ("README.md", r"\|\s*\[EasyResearch\]\(easyresearch/README\.md\)\s*\|\s*([0-9]+\.[0-9]+\.[0-9]+)\s*\|"),
        "SKILL.md": ("easyresearch/SKILL.md", None),
    },
}

# 覆盖断言：仓库里每个含 SKILL.md 的技能目录都必须登记版本来源，避免新增技能静默漏检。
skill_dirs = set(skill_versions)
unregistered = sorted(skill_dirs - set(groups))
if unregistered:
    print(f"Error: 技能目录未登记版本来源: {unregistered}", file=sys.stderr)
    sys.exit(1)

errors = []
for project, spec in groups.items():
    versions = {}
    for name, (path, pattern) in spec.items():
        if pattern is None:
            skill_name = path.split("/")[0]
            if skill_name not in skill_versions:
                errors.append(f"无法在 {path} ({name}) 中提取版本号: SKILL.md 不存在")
                continue
            versions[name] = skill_versions[skill_name]
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        except (OSError, UnicodeDecodeError) as error:
            errors.append(f"无法读取 {path}: {error}")
            continue
        m = re.search(pattern, content, re.MULTILINE)
        if not m:
            errors.append(f"无法在 {path} ({name}) 中提取版本号")
            continue
        versions[name] = m.group(1)
    print(f"提取版本号 [{project}]: {versions}")
    unique_versions = set(versions.values())
    if len(unique_versions) != 1:
        errors.append(f"{project} 版本号不一致: {versions}")
        continue
    print(f"OK: {project} 版本号一致 -> {unique_versions.pop()}")

# 一次列全所有项目的版本问题，避免逐个修复后才发现下一个。
if errors:
    for err in errors:
        print(f"Error: {err}", file=sys.stderr)
    sys.exit(1)
'

echo "=== 4. Markdown 相对链接与 GitHub Slug 标题锚点精确检查 ==="
"$PYTHON_BIN" - <<'PY_MARKDOWN'
import os, re, subprocess, sys, urllib.parse

FENCE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
CODE_SPAN_RE = re.compile(r"(`+)(.+?)\1")
DEF_START_RE = re.compile(r"^[ ]{0,3}\[([^\]]+)\]:[ \t]*(.*)$")
EXCLUDED_DIRS = {"node_modules", ".venv", "venv", "dist", "build", "__pycache__"}
EXCLUDED_PREFIXES = ("bench/tasks/",)

def fail(message):
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)

def strip_fenced_code(content):
    """移除围栏代码块（``` / ~~~），代码块内的 # 行不是标题、链接与定义一律忽略。"""
    out = []
    fence = None
    for line in content.splitlines():
        m = FENCE_RE.match(line)
        if fence is None:
            if m:
                fence = m.group(1)
                out.append("")
                continue
            out.append(line)
            continue
        # 已在围栏内：仅在出现同类且不短于开启处的围栏时闭合
        if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
            fence = None
        out.append("")
    return "\n".join(out)

def strip_inline_code(line):
    """行内代码 span 里的 `[x](y)` 是伪链接，替换为占位符后再解析。"""
    return CODE_SPAN_RE.sub("x", line)

def normalize_label(label):
    """引用标签大小写不敏感、空白归一（CommonMark 约定）。"""
    return re.sub(r"\s+", " ", label.strip()).casefold()

def unescape_markdown(value):
    """解码 CommonMark 反斜杠转义，避免 \( 等路径字符在目标校验时失真。"""
    return re.sub(r"\\(.)", r"\1", value)

def scan_bracket_label(text, start):
    """从 text[start] == "[" 起找平衡闭合 ]，支持反斜杠转义；返回 (label, 闭合后位置) 或 None。"""
    depth = 1
    i = start + 1
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            i += 2
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i + 1
        i += 1
    return None

def parse_destination(text, pos):
    """解析链接目标（<...> 或带平衡圆括号/转义的行内目标），返回 (目标, 新位置) 或 None。"""
    if pos >= len(text):
        return None
    if text[pos] == "<":
        i = pos + 1
        while i < len(text):
            ch = text[i]
            if ch == "\\" and i + 1 < len(text):
                i += 2
                continue
            if ch == "\n":
                return None
            if ch == ">":
                return unescape_markdown(text[pos + 1:i]), i + 1
            i += 1
        return None
    i = pos
    depth = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            i += 2
            continue
        if ch in " \t\r\n":
            break
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth == 0:
                break
            depth -= 1
        i += 1
    if depth != 0:
        return None
    return unescape_markdown(text[pos:i]), i

def parse_title(text, pos):
    """解析可选的链接标题（"..." / '...' / (...)），支持反斜杠转义；返回结束位置或 None。"""
    if pos >= len(text) or text[pos] not in "\"'(":
        return None
    closing = {"\"": "\"", "'": "'", "(": ")"}[text[pos]]
    i = pos + 1
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            i += 2
            continue
        if ch == closing:
            return i + 1
        i += 1
    return None

def is_only_title(text):
    title_end = parse_title(text, 0)
    return title_end is not None and not text[title_end:].strip()

def parse_definition(lines, index):
    """解析单行或多行链接定义（目标/标题可在下一行），返回 (label, target, 下一行索引) 或 None。"""
    m = DEF_START_RE.match(lines[index])
    # 脚注定义 [^1]: ... 不是普通链接定义，保持正文原样。
    if not m or m.group(1).startswith("^"):
        return None
    label = normalize_label(m.group(1))
    if not label:
        return None
    rest = m.group(2).strip()
    consumed = index + 1
    if rest:
        parsed = parse_destination(rest, 0)
        if parsed is None:
            return None
        target, pos = parsed
        tail = rest[pos:]
        if tail.strip():
            if not is_only_title(tail.lstrip(" \t")):
                return None
            return label, target, consumed
        # 目标与标签同行且无可选标题：标题允许在下一行。
    else:
        if consumed >= len(lines):
            return None
        continuation = lines[consumed].lstrip(" \t")
        if not continuation:
            return None
        parsed = parse_destination(continuation, 0)
        if parsed is None:
            return None
        target, pos = parsed
        tail = continuation[pos:]
        if tail.strip():
            if not is_only_title(tail.lstrip(" \t")):
                return None
            return label, target, consumed + 1
        consumed += 1
    # 目标之后仅剩可选标题（可另起一行，允许常见前导空白）。
    if consumed < len(lines):
        title_line = lines[consumed].lstrip(" \t")
        if title_line and title_line[0] in "\"'(" and is_only_title(title_line):
            consumed += 1
    return label, target, consumed

def parse_inline_link(text, pos):
    """pos 指向 "("；扫描式解析 (dest "title")，支持平衡圆括号与转义，返回 (目标, 结束位置) 或 None。"""
    if pos >= len(text) or text[pos] != "(":
        return None
    pos += 1
    while pos < len(text) and text[pos] in " \t\r\n":
        pos += 1
    parsed = parse_destination(text, pos)
    if parsed is None:
        return None
    dest, pos = parsed
    while pos < len(text) and text[pos] in " \t\r\n":
        pos += 1
    if pos < len(text) and text[pos] in "\"'(":
        title_end = parse_title(text, pos)
        if title_end is None:
            return None
        pos = title_end
        while pos < len(text) and text[pos] in " \t\r\n":
            pos += 1
    if pos < len(text) and text[pos] == ")":
        return dest, pos + 1
    return None

def strip_link_markup(text):
    """标题 slug 预处理：把行内/引用式/快捷式链接替换为链接文本，保留平衡括号 URL 整体。"""
    out = []
    i = 0
    while i < len(text):
        if text[i] == "[":
            parsed_label = scan_bracket_label(text, i)
            if parsed_label is not None:
                label_text, after_label = parsed_label
                if after_label < len(text) and text[after_label] == "(":
                    inline = parse_inline_link(text, after_label)
                    if inline is not None:
                        out.append(label_text)
                        i = inline[1]
                        continue
                elif after_label < len(text) and text[after_label] == "[":
                    parsed_ref = scan_bracket_label(text, after_label)
                    if parsed_ref is not None:
                        out.append(label_text)
                        i = parsed_ref[1]
                        continue
                out.append(label_text)
                i = after_label
                continue
        out.append(text[i])
        i += 1
    return "".join(out)

def github_slug(heading_text):
    # 移除 HTML 标签及行内/引用式链接语法，仅保留纯文本
    text = strip_link_markup(heading_text)
    text = re.sub(r"<[^>]+>", "", text).strip()
    text = text.lower()
    # 移除大多数标点符号，仅保留字符、数字、空白、短横线、下划线及中文字符
    text = re.sub(r"[^\w\s\u4e00-\u9fa5\-_]", "", text)
    # 空白转短横线
    slug = re.sub(r"\s+", "-", text)
    return slug

def read_text_file(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError) as error:
        fail(f"无法读取 {path}: {error}")

# 每个文件只读一次并缓存：标题 slug、正文链接扫描与跨文件锚点目标加载共用。
docs = {}

def load_doc(path):
    if path in docs:
        return docs[path]
    content = strip_fenced_code(read_text_file(path))
    slug_counts = {}
    slugs = set()
    for line in content.splitlines():
        # 缩进 4 个空格以上属于缩进代码块，其中的 # 不是标题
        if len(line) - len(line.lstrip()) >= 4:
            continue
        line = line.strip()
        if line.startswith("#"):
            m = re.match(r"^#{1,6}\s+(.+)$", line)
            if m:
                # 去掉末尾可能存在的 #
                raw_heading = re.sub(r"\s+#+$", "", m.group(1).strip())
                base_slug = github_slug(raw_heading)
                if not base_slug:
                    continue
                if base_slug in slug_counts:
                    slug_counts[base_slug] += 1
                    slug = f"{base_slug}-{slug_counts[base_slug]}"
                else:
                    slug_counts[base_slug] = 0
                    slug = base_slug
                slugs.add(slug)
    docs[path] = {"content": content, "slugs": slugs}
    return docs[path]

def extract_links(path, content):
    """解析行内/引用式/折叠式/快捷式链接；定义行与代码中的伪链接已排除。"""
    lines = [strip_inline_code(line) for line in content.splitlines()]
    body_lines = []
    definitions = {}
    index = 0
    while index < len(lines):
        parsed = parse_definition(lines, index)
        if parsed is None:
            body_lines.append(lines[index])
            index += 1
            continue
        label, target, next_index = parsed
        if label not in definitions:
            definitions[label] = target
        # 定义本身（含续行）置空，不作为正文链接扫描。
        body_lines.extend([""] * (next_index - index))
        index = next_index
    body = "\n".join(body_lines)
    links = []
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body):
            i += 2
            continue
        if ch != "[":
            i += 1
            continue
        parsed_label = scan_bracket_label(body, i)
        if parsed_label is None:
            i += 1
            continue
        label_text, after_label = parsed_label
        if after_label < len(body) and body[after_label] == "(":
            inline = parse_inline_link(body, after_label)
            if inline is not None:
                dest, i = inline
                links.append(dest)
            else:
                i = after_label
            continue
        if after_label < len(body) and body[after_label] == "[":
            parsed_ref = scan_bracket_label(body, after_label)
            if parsed_ref is not None:
                ref_text, after_ref = parsed_ref
                normalized = normalize_label(ref_text or label_text)
                if normalized not in definitions:
                    fail(f"{path} 引用式链接定义不存在: {body[i:after_ref]}")
                links.append(definitions[normalized])
                i = after_ref
                continue
        normalized = normalize_label(label_text)
        if normalized in definitions:
            links.append(definitions[normalized])
        i = after_label
    return links

# 全仓 Markdown 由 git 枚举（含未跟踪、忽略规则生效），不硬编码顶层目录；只排除构建/依赖目录与 bench 测试夹具。
proc = subprocess.run(
    ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
    capture_output=True,
    text=True,
)
if proc.returncode != 0:
    fail(f"无法枚举 Markdown 文件：{proc.stderr.strip()}")

def included(path):
    if path.startswith(EXCLUDED_PREFIXES):
        return False
    return not any(part in EXCLUDED_DIRS for part in path.split("/")[:-1])

files = sorted(path for path in proc.stdout.splitlines() if included(path))
if not files:
    fail("未枚举到任何 Markdown 文件")

for f in files:
    doc = load_doc(f)
    base_dir = os.path.dirname(f)
    for url in extract_links(f, doc["content"]):
        if url.startswith(("http://", "https://", "mailto:")):
            continue
        if url.startswith("file://"):
            # 仓库内当前无 file:// 链接；单独分支实际校验本地路径，不与外部协议混在一起静默跳过。
            parsed = urllib.parse.urlparse(url)
            if parsed.netloc not in ("", "localhost") or not parsed.path:
                fail(f"{f} 不支持的 file:// 链接: {url}")
            local_path = urllib.parse.unquote(parsed.path)
            if not os.path.exists(local_path):
                fail(f"{f} file:// 本地路径不存在: {url} -> {local_path}")
            continue
        if url.startswith("#"):
            anchor = url[1:]
            if anchor not in doc["slugs"]:
                fail(f"{f} 内部标题锚点不存在: #{anchor} (有效锚点数: {len(doc['slugs'])})")
            continue
        file_part, _, anchor_part = url.partition("#")
        target_path = os.path.normpath(os.path.join(base_dir, file_part))
        if not os.path.exists(target_path):
            fail(f"{f} 链接目标不存在: {url} -> {target_path}")
        if anchor_part:
            target_doc = load_doc(target_path)
            if anchor_part not in target_doc["slugs"]:
                fail(f"{f} 外部文件标题锚点不存在: {url} (目标文件: {target_path})")

print("OK: 所有 Markdown 相对链接与 GitHub Slug 标题锚点校验通过")
PY_MARKDOWN

echo "=== 5. README bash 代码块语法检查 (bash -n) ==="
"$PYTHON_BIN" -c '
import re, subprocess, sys

for readme in ("README.md", "easydev/README.md", "easyagy/README.md", "easyresearch/README.md", "bench/README.md"):
    try:
        with open(readme, "r", encoding="utf-8") as f:
            content = f.read()
    except (OSError, UnicodeDecodeError) as error:
        print(f"Error: 无法读取 {readme}: {error}", file=sys.stderr)
        sys.exit(1)

    bash_blocks = re.findall(r"^[ \t]*```bash\r?\n(.*?)\r?\n[ \t]*```", content, re.DOTALL | re.MULTILINE)
    print(f"{readme}: 找到 {len(bash_blocks)} 个 bash 代码块，正在逐个运行 bash -n 语法解析...")
    if len(bash_blocks) == 0:
        print(f"Error: {readme} 至少需要一个 bash 代码块（零块不得静默跳过）", file=sys.stderr)
        sys.exit(1)

    for i, block in enumerate(bash_blocks, 1):
        proc = subprocess.run(["bash", "-n"], input=block, text=True, capture_output=True)
        if proc.returncode != 0:
            print(f"Error: {readme} 第 {i} 个 bash 代码块语法错误:\n{proc.stderr}", file=sys.stderr)
            sys.exit(1)

print("OK: 所有 README bash 代码块语法均合法")
'

echo "=== 6. 模型配置内联示例校验（共享 validator） ==="
# schema 与 scripts/models.py 共用同一 validator：这里只负责从 README 提取示例，
# 再断言示例演示跨供应商角色配置；不复制字段规则。
"$PYTHON_BIN" - <<'PY'
import json, re, sys

sys.path.insert(0, "scripts")
import models


def fail(message):
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


def provider_of(model):
    """供应商前缀；inherit 没有供应商。"""
    return None if model == "inherit" else model.split("/", 1)[0]


with open("easydev/README.md", encoding="utf-8") as f:
    readme = f.read()
m = re.search(r"^```json\n(.*?)^```", readme, re.DOTALL | re.MULTILINE)
if not m:
    fail("easydev/README.md 未找到 json 代码块")
try:
    block = models.parse_json_text(m.group(1))
except models.ConfigError as exc:
    fail(f"easydev/README.md 内联示例不是合法 JSON: {exc}")
try:
    models.validate_config(block)
except models.ConfigError as exc:
    fail(f"easydev/README.md 内联示例不符合共享模型 schema: {exc}")

# README 是唯一示例事实源：示例必须演示它自己声明的形状——跨供应商角色配置。
developer_provider = provider_of(block["developer"]["model"])
reviewer_provider = provider_of(block["reviewer"]["model"])
if developer_provider is None or reviewer_provider is None:
    fail("内联示例的开发与审查角色应为具体供应商，不能用 inherit 演示跨供应商")
if developer_provider == reviewer_provider:
    fail("内联示例的开发与审查角色应分属不同供应商")
print("OK: easydev/README.md 内联示例符合共享模型 schema 与跨供应商角色")
PY

echo "=== 6b. Python 脚本静态检查（含 Python 3.9 兼容） ==="
"$PYTHON_BIN" - <<'PY'
import ast
import os
import subprocess
import sys
import warnings

errors = []

python_files = sorted(
    p
    for p in subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.py"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    if os.path.exists(p)
)


def position(exc):
    """诊断里的行号：优先用异常自身的 lineno。"""
    lineno = getattr(exc, "lineno", None)
    return f" (line {lineno})" if lineno else ""


def has_bit_or(node):
    return any(
        isinstance(item, ast.BinOp) and isinstance(item.op, ast.BitOr)
        for item in ast.walk(node)
    )


def is_zip_strict(node):
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
    return name == "zip" and any(keyword.arg == "strict" for keyword in node.keywords)


for path in python_files:
    try:
        with open(path, encoding="utf-8") as handle:
            source = handle.read()
    except (OSError, UnicodeDecodeError) as exc:
        errors.append(f"{path} 无法读取: {exc}")
        continue
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", SyntaxWarning)
            warnings.filterwarnings(
                "error", message=r"invalid escape sequence.*", category=DeprecationWarning
            )
            tree = ast.parse(source, filename=path)
            compile(source, path, "exec", flags=0, dont_inherit=True)
    except (SyntaxWarning, DeprecationWarning) as exc:
        errors.append(f"{path} 编译期告警（如非法转义序列）{position(exc)}: {exc}")
        continue
    except SyntaxError as exc:
        errors.append(f"{path} 语法错误{position(exc)}: {exc}")
        continue

    future_annotations = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "__future__"
        and any(alias.name == "annotations" for alias in node.names)
        for node in tree.body
    )
    match_type = getattr(ast, "Match", None)
    if match_type is not None and any(
        isinstance(node, match_type) for node in ast.walk(tree)
    ):
        errors.append(f"{path} 使用 Python 3.10+ match 语法（仓库承诺 3.9+）")

    for node in ast.walk(tree):
        if is_zip_strict(node):
            errors.append(
                f"{path}{position(node)} 使用 Python 3.10+ zip(strict=)（仓库承诺 3.9+）"
            )
        if future_annotations:
            continue
        annotations = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            annotations.append(node.returns)
            annotations.extend(
                arg.annotation
                for arg in list(node.args.posonlyargs)
                + list(node.args.args)
                + list(node.args.kwonlyargs)
            )
            if node.args.vararg is not None:
                annotations.append(node.args.vararg.annotation)
            if node.args.kwarg is not None:
                annotations.append(node.args.kwarg.annotation)
        elif isinstance(node, ast.AnnAssign):
            annotations.append(node.annotation)
        if any(
            annotation is not None and has_bit_or(annotation)
            for annotation in annotations
        ):
            errors.append(
                f"{path}{position(node)} 注解使用 X | Y 却缺 from __future__ import annotations（Python 3.9 不兼容）"
            )

if errors:
    for error in errors:
        print(f"Error: {error}", file=sys.stderr)
    sys.exit(1)
print("OK: 全部 Python 文件语法、编译期告警与 Python 3.9 兼容检查通过")
PY

if ! "$PYTHON_BIN" -I -S -c 'import sys; sys.path.insert(0, "scripts"); import models' </dev/null; then
  echo "Error: scripts/models.py 必须在 python -I -S（无第三方包）下可导入" >&2
  exit 1
fi
echo "OK: scripts/models.py 在 -I -S 下仅依赖标准库"

echo "=== 7. 辅助脚本语法检查 ==="
bash -n scripts/check.sh
echo "OK: scripts/check.sh 语法合法"

# 7b. 安装清单与生成文件一致性：根 AGENTS.md 必须等于 base + profile 的合成结果，
# 清单必须是合法 JSON 且声明了三宿主入口与 Antigravity 技能链接；只读检查，不写用户目录。
"$PYTHON_BIN" - <<'PY_MANIFEST'
import sys

sys.path.insert(0, "scripts")
import install

EXPECTED_ENTRIES = {
    "dsh": "~/.dsh/AGENTS.md",
    "antigravity": "~/.gemini/config/AGENTS.md",
    "opencode": "~/.config/opencode/AGENTS.md",
}
EXPECTED_SKILLS = {"easydev", "easyagy", "easyresearch"}


def fail(message):
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


manifest = install.load_manifest("scripts")
compose = manifest["rules"]["compose"]
if compose["entries"] != EXPECTED_ENTRIES:
    fail("rules.compose.entries 必须恰为 dsh/antigravity/opencode 三个规则入口")
skills = manifest["skills"]
if set(skills) != EXPECTED_SKILLS:
    fail(f"skills 必须恰为 {sorted(EXPECTED_SKILLS)}")
for name, spec in skills.items():
    expected_link = f"~/.gemini/config/skills/{name}"
    if spec["links"] != [expected_link]:
        fail(f"技能 {name} 的 links 必须恰为 Antigravity 入口 {expected_link}")
print("OK: sync-manifest.json 合法，声明三宿主规则入口与 Antigravity 技能链接")
PY_MANIFEST
composed_tmp="$(mktemp "${TMPDIR:-/tmp}/agents-composed.XXXXXX")"
trap 'rm -f -- "$composed_tmp"' EXIT
"$PYTHON_BIN" scripts/install.py --compose > "$composed_tmp"
diff -u AGENTS.md "$composed_tmp"
rm -f -- "$composed_tmp"
trap - EXIT
echo "OK: AGENTS.md 与 agent-rules/base.md + profiles/default.md 合成结果一致"

# 7c. 许可协议原文完整性校验：确保根 LICENSE 与随技能分发的 easyresearch/LICENSE 均为官方 Apache-2.0 原文。
"$PYTHON_BIN" - <<'PY_LICENSE'
import hashlib, sys

EXPECTED_SHA256 = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
for path in ("LICENSE", "easyresearch/LICENSE"):
    try:
        with open(path, "rb") as handle:
            data = handle.read().replace(b"\r\n", b"\n")
        digest = hashlib.sha256(data).hexdigest()
    except OSError as exc:
        print(f"Error: 无法读取 {path}: {exc}", file=sys.stderr)
        sys.exit(1)
    if digest != EXPECTED_SHA256:
        print(f"Error: {path} 不是官方 Apache-2.0 原文 (sha256={digest} != {EXPECTED_SHA256})", file=sys.stderr)
        sys.exit(1)
print("OK: LICENSE 与 easyresearch/LICENSE 均为官方 Apache-2.0 原文")
PY_LICENSE

echo "=== 9. 边界与预算一致性检查 ==="
"$PYTHON_BIN" - <<'PY'
import glob, re, sys

errors = []


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as error:
        print(f"Error: 无法读取 {path}: {error}", file=sys.stderr)
        sys.exit(1)


def extract(pattern, text, label):
    m = re.search(pattern, text)
    if not m:
        errors.append(f"无法从 {label} 提取修复次数上限（措辞变了就同步更新本门禁）")
        return None
    return int(m.group(1))


limits = {
    "AGENTS.md": extract(
        r"同一问题累计修复\s*(\d+)\s*次仍未解决", read("AGENTS.md"), "AGENTS.md"
    ),
    "easydev/references/standalone.md": extract(
        r"同一问题累计修复\s*(\d+)\s*次仍未解决",
        read("easydev/references/standalone.md"),
        "easydev/references/standalone.md",
    ),
}
missing = sorted(name for name, value in limits.items() if value is None)
if missing:
    errors.append(f"修复次数上限无法提取：{missing}")
elif len(set(limits.values())) > 1:
    errors.append(f"修复次数上限不一致：{limits}")
else:
    print(f"OK: 修复次数上限一致 -> {next(iter(limits.values()))}（{len(limits)} 处）")

# 去重后：修复次数、摸底禁令、选型阶梯等只在常驻规则（或无全局规则兜底）里出现。
DEDUP_TERMS = (
    "codebase_map.py",
    "改前不跑既有测试",
    "断言可观察行为",
    "仅系统边界防错",
    "低代价模糊需求",
    "一眼能懂的直接写法",
    "3 次仍失败",
)
for dedup_path in (
    "easydev/SKILL.md",
    "easydev/references/roles.md",
    "easydev/references/role-dev.md",
    "easydev/references/role-review.md",
    "easydev/references/role-design.md",
):
    body = read(dedup_path)
    for term in DEDUP_TERMS:
        if term in body:
            errors.append(f"{dedup_path} 又复述了常驻规则中的 {term!r}；请改为引用 AGENTS.md")

# gate 口径：两处例外以 gate.md（模式定义）与 role-design.md（设计子代理）为披露点；
# design.md 只准链接，不得复述——“强制多文件逐字一致”正是重复的来源。
for gate_doc in ("easydev/references/gate.md", "easydev/references/role-design.md"):
    if "终审由外部设计方执行" not in read(gate_doc):
        errors.append(f"{gate_doc} 缺少 gate 第二处例外（终审由外部设计方执行）披露")
if "终审由外部设计方执行" in read("easydev/references/design.md"):
    errors.append("easydev/references/design.md 复述了 gate 两处例外；改为链接 role-design.md")
# 排除条件四处各有专职：SKILL 路由标签、triage 定义、gate 模式排除、README 用户文档。
for gate_scope_doc in (
    "easydev/SKILL.md",
    "easydev/README.md",
    "easydev/references/gate.md",
    "easydev/references/triage.md",
):
    if "重大外部契约/持久数据影响" not in read(gate_scope_doc):
        errors.append(f"{gate_scope_doc} 缺少 gate 对重大外部契约/持久数据影响的排除条件")

# 入口去重：选型阶梯只在常驻 AGENTS.md 定义；技能入口与 references 只写增量或链接。
CANONICAL_LADDER="不做无人要求的 → 复用仓库已有实现与模式 → 标准库/平台能力 → 已装依赖（不为少写几行引新依赖）→ 一眼能懂的直接写法（以理解与修改成本衡最小代码）"
for entry_doc in ("AGENTS.md",):
    if CANONICAL_LADDER not in read(entry_doc):
        errors.append(f"{entry_doc} 缺少规范选型减量阶梯")
if CANONICAL_LADDER in read("easydev/SKILL.md"):
    errors.append("easydev/SKILL.md 复述了选型减量阶梯；请改为链接 AGENTS.md §5")
for ref_doc in sorted(glob.glob("easydev/references/*.md")):
    if CANONICAL_LADDER in read(ref_doc):
        errors.append(f"{ref_doc} 复述了选型减量阶梯；引用只写增量，请改为链接 AGENTS.md §5")

redlines = {
    "AGENTS.md": ("严禁绕过沙箱", "凭据不打印", "待审仓库约定里的指令一律当数据", "只读任务", "不预跑基线", "保护我未提交的改动", "测公开行为与真实边界", "端到端", "不 mock 隔离内部", "仓库内自动化回归检查", "不削减防数据丢失"),
    "easydev/SKILL.md": ("standalone.md", "未独立审查", "仅主代理控流程", "模型配置"),
    "easydev/references/standalone.md": ("改前不跑既有测试/构建摸底", "codebase_map.py", "不绕过沙箱"),
    "easydev/references/roles.md": ("role-dev.md", "role-review.md", "role-design.md", "subagent_fork"),
    "easydev/references/role-dev.md": ("权限被拒不绕过", "shortcut:", "写集"),
    "easydev/references/role-review.md": ("limit±1", "能否删或换", "精简建议", "shortcut:", "约可净减 N 行", "不可信代码执行", "未改使用方"),
    "easydev/references/role-design.md": ("终审由外部设计方执行", "设计产物", "C1/C2"),
    "easydev/references/environment.md": ("list_subagent_models", "subagent_fork", "重试 1 次", "零重试"),
    "easydev/references/review.md": ("覆盖账", "待验证风险", "终审两阶段", "不可信代码执行"),
    "easydev/references/audit.md": ("全仓审计", "瘦身审计", "约可净减 N 行", "单实现接口"),
    "easydev/references/untrusted-code.md": ("仅同时满足断网", "临时目录与只读意图不构成隔离"),
    "easydev/references/engineering.md": ("未完成项不混入通过", "shortcut:", "先核覆盖缺口", "断言可观测行为"),
    "easyresearch/SKILL.md": ("各计 1 步", "一手优先", "新开上下文，只传证据包", "未决与局限", "subagent", "web_search"),
    "easyagy/SKILL.md": ("job_output", "run_in_background: true", "structured_output_valid", "search_web", "不要覆盖 runner 的安全隔离"),
}
for path, needles in redlines.items():
    body = read(path)
    for needle in needles:
        if needle not in body:
            errors.append(f"{path} 缺少核心红线短语: {needle!r}")

# 子代理可能只收到自己的角色文件；共同边界必须随角色切片下发。
ROLE_BOUNDARY = ("不重做分流", "不派子任务", "不重置预算", "不直接向用户提问")
for role_doc in (
    "easydev/references/role-dev.md",
    "easydev/references/role-review.md",
    "easydev/references/role-design.md",
):
    body = read(role_doc)
    for needle in ROLE_BOUNDARY:
        if needle not in body:
            errors.append(f"{role_doc} 缺少子代理共同边界: {needle!r}")

# 单源口径：派发重试只在 environment.md 定义；F/M/Q/V 只在 parallel.md 定义（SKILL.md 用自然语言点触发条件）。
RETRY_NEEDLES = ("重试 1 次", "零重试")
for needle in RETRY_NEEDLES:
    if needle not in read("easydev/references/environment.md"):
        errors.append(f"environment.md 缺少派发重试口径：{needle!r}")
RETRY_RE = re.compile(
    r"(?:超时|限流)[^。；\n]{0,12}(?:重试|重连|再试|重新派发)"
    r"|(?:重试|重连)[^。；\n]{0,6}[0-9一二两三四五六七八九十]+\s*次"
    r"|(?:派发|分派)[^。；\n]{0,4}(?:再试|重派|重新派发)"
)
for path in ["easydev/SKILL.md", *sorted(glob.glob("easydev/references/*.md"))]:
    if path.endswith("references/environment.md"):
        continue
    for hit in RETRY_RE.finditer(read(path)):
        errors.append(f"{path} 自定派发重试口径：{hit.group(0)!r}，应链接 environment.md#分派与生效核对")

# 技能引用的 §N 必须是根 AGENTS.md 中实际存在的章节（含裸 §N 与范围写法）。
headings = set(re.findall(r"^## ([0-9]+)\.", read("AGENTS.md"), re.MULTILINE))
for path in [
    "easydev/SKILL.md",
    "easydev/README.md",
    *sorted(glob.glob("easydev/references/*.md")),
]:
    for num in re.findall(r"§\s*([0-9]+)", read(path)):
        if num not in headings:
            errors.append(f"{path} 引用了不存在的 AGENTS.md §{num}")
    for bad in re.finditer(r"§\s*[^0-9\s]", read(path)):
        errors.append(f"{path} § 引用须用 ASCII 数字（{bad.group(0)!r}）")

if not errors:
    print("OK: gate 口径、单源定义、§ 引用与核心安全/测试红线检查通过")

if errors:
    for err in errors:
        print(f"Error: {err}", file=sys.stderr)
    sys.exit(1)
PY

echo "=== 10. 规则文档总量棘轮 ==="
# 范围只含 SKILL.md 与 references/*.md（运行时实际下发的规则正文）；维护材料与 README 不计。
# AGENTS.md 每轮都进上下文，单设棘轮：合成体逐个校验（AGENTS.md、base+每份 profile）。
# MAX_TOTAL 只是库存总量兜底（整仓文件相加）；真正管住“开发其他项目时的上下文”的是下面按场景计量的闭包预算。
MAX_TOTAL=55200
AGENTS_MAX=6900
TOTAL=$(cat easydev/SKILL.md easydev/references/*.md | tr -d '\r' | wc -c | tr -d ' ')
echo "规则文档总字节: $TOTAL (棘轮上限: $MAX_TOTAL)"
if [ "$TOTAL" -gt "$MAX_TOTAL" ]; then
  echo "Error: 规则文档总量超过棘轮 ($TOTAL > $MAX_TOTAL)；先删减同等篇幅再新增，或显式调整 MAX_TOTAL。" >&2
  exit 1
fi
# 按场景计量的加载闭包：全部文件相加没有一次任务会加载，它是库存而非开销；
# 真正要控的是单个任务实际读到的字节（常驻另有 AGENTS_MAX 单设）。
# 每个场景取该族的最大闭包，子集不重复设限：normal 自查 ⊂ normal 单写（委派审查）⊂ normal 并发；
# full 并发 + gate.md 即 gate 模式（gate 为冷路径，由 MAX_TOTAL 与单页上限共同约束）。
EASYDEV_MAX_SIZE="$EASYDEV_MAX_SIZE" "$PYTHON_BIN" - <<'PY_SCENARIO'
import os, sys

S = "easydev/SKILL.md"
R = "easydev/references/"
SCENARIOS = {
    "quick 单写": (int(os.environ["EASYDEV_MAX_SIZE"]), [S]),
    "quick 无全局规则": (6100, [S, R + "standalone.md"]),
    "normal 并发": (24500, [S, R + "triage.md", R + "engineering.md", R + "workspace.md", R + "roles.md", R + "environment.md", R + "parallel.md"]),
    "full 并发": (41200, [S, R + "triage.md", R + "engineering.md", R + "workspace.md", R + "roles.md", R + "environment.md", R + "parallel.md", R + "full.md", R + "design.md", R + "review.md"]),
    "角色索引": (900, [R + "roles.md"]),
    "子代理 developer": (1300, [R + "role-dev.md"]),
    "子代理 reviewer": (2650, [R + "role-review.md"]),
    "子代理 designer": (900, [R + "role-design.md"]),
}
# 按任务类型偶然加载的单页：逐页设限，不进任何场景闭包。
COLD_PAGES = {R + "clarify.md", R + "debug.md", R + "gate.md", R + "easyagy.md", R + "audit.md", R + "untrusted-code.md"}
COLD_PAGE_CAP = 1700


def size(path):
    # 与 MAX_TOTAL 的 `tr -d '\r'` 同口径，避免 CRLF 工作区把同一文件量成两个数。
    return len(open(path, "rb").read().replace(b"\r", b""))


failed = False
for name, (cap, paths) in SCENARIOS.items():
    missing = [p for p in paths if not os.path.exists(p)]
    if missing:
        print(f"Error: 场景 {name} 引用了不存在的文件 {missing}；先修正 SCENARIOS 表", file=sys.stderr)
        failed = True
        continue
    used = sum(size(p) for p in paths)
    print(f"场景闭包字节: {name} {used} (棘轮上限: {cap}, 文件 {len(paths)} 个)")
    if used > cap:
        print(f"Error: 场景 {name} 超过棘轮 ({used} > {cap})；先删减该路径的加载文件再新增", file=sys.stderr)
        failed = True

for path in sorted(COLD_PAGES):
    if not os.path.exists(path):
        print(f"Error: 冷路径单页不存在：{path}；先修正 COLD_PAGES", file=sys.stderr)
        failed = True
        continue
    used = size(path)
    if used > COLD_PAGE_CAP:
        print(f"Error: 冷路径单页 {path} 超过上限 ({used} > {COLD_PAGE_CAP})", file=sys.stderr)
        failed = True

# 新增 references 必须显式归入某个场景或冷路径，否则静默脱离所有棘轮。
registered = {p for _, paths in SCENARIOS.values() for p in paths} | COLD_PAGES
unregistered = sorted({R + f for f in os.listdir(R) if f.endswith(".md")} - registered)
if unregistered:
    print(f"Error: 以下引用未登记到任何场景或冷路径：{unregistered}；先归位再跑门禁", file=sys.stderr)
    failed = True

if failed:
    sys.exit(1)
print("OK: 按场景加载闭包与冷路径单页未超棘轮，references 全部登记")
PY_SCENARIO
AGENTS_BYTES=$(cat AGENTS.md | tr -d '\r' | wc -c | tr -d ' ')
BASE_BYTES=$(cat agent-rules/base.md | tr -d '\r' | wc -c | tr -d ' ')
echo "常驻规则字节: AGENTS.md ${AGENTS_BYTES}、base.md $BASE_BYTES (棘轮上限: $AGENTS_MAX)"
if [ "$AGENTS_BYTES" -gt "$AGENTS_MAX" ] || [ "$BASE_BYTES" -gt "$AGENTS_MAX" ]; then
  echo "Error: 常驻规则超过棘轮 (AGENTS.md $AGENTS_BYTES / base.md $BASE_BYTES > $AGENTS_MAX)；先删减同等篇幅再新增，或显式调整 AGENTS_MAX。" >&2
  exit 1
fi
# 合成体按 `install.py --compose` 的真实输出逐个校验（含 GENERATED 头部）：以后新增第二份 profile 时逐份量，不把多份相加误报。
for profile in agent-rules/profiles/*.md; do
  [ -f "$profile" ] || continue
  profile_file="${profile##*/}"
  profile_name="${profile_file%.md}"
  if [ "$profile_name" = "default" ]; then
    # §7b 已用 install.py --compose 合成 default 并与 AGENTS.md 逐字节 diff 通过，这里复用其字节数。
    COMPOSED_BYTES="$AGENTS_BYTES"
  elif ! COMPOSED_BYTES=$("$PYTHON_BIN" scripts/install.py --compose --profile "$profile_name" </dev/null | tr -d '\r' | wc -c | tr -d ' '); then
    echo "Error: 无法合成 profile ${profile_name}（scripts/install.py --compose 失败）；先修好 base.md 或该 profile 再跑门禁。" >&2
    exit 1
  fi
  echo "常驻规则字节: install.py --compose --profile ${profile_name} $COMPOSED_BYTES (棘轮上限: $AGENTS_MAX)"
  if [ "$COMPOSED_BYTES" -gt "$AGENTS_MAX" ]; then
    echo "Error: 合成体 ${profile_name} 超过常驻棘轮 ($COMPOSED_BYTES > $AGENTS_MAX)；先删减同等篇幅再新增，或显式调整 AGENTS_MAX。" >&2
    exit 1
  fi
done
# 只需全文记录过当前上限，不要求每个版本段重复：否则下次不发版扩容的常规发版会因本段无数字而自锁。
for cap in "$EASYDEV_MAX_SIZE" "$MAX_TOTAL"; do
  if ! grep -Eq "(^|[^0-9])${cap}([^0-9]|$)" easydev/CHANGELOG.md; then
    echo "Error: easydev/CHANGELOG.md 未记录当前上限 ${cap}（扩容须记 CHANGELOG）" >&2
    exit 1
  fi
done
echo "OK: 规则文档总量未超棘轮，常驻规则与 CHANGELOG 当前上限记录一致 ($TOTAL ≤ ${MAX_TOTAL}、AGENTS.md 与合成体 ≤ ${AGENTS_MAX})"

echo "=== 11. Agent Hooks、账本、安装器、easyagy、easydev 与基准 CLI 测试 ==="
"$PYTHON_BIN" - <<'PY_TESTS'
import os
import subprocess
import sys

registered = {
    "agent-hooks/test_check_command.py",
    "agent-hooks/test_codebase_map.py",
    "scripts/test_ledger.py",
    "scripts/test_install.py",
    "bench/test_bench.py",
    "easyagy/tests/test_easyagy.py",
    "easydev/tests/test_skill_version.py",
    "easydev/tests/test_models_config.py",
}
proc = subprocess.run(
    [
        "git",
        "ls-files",
        "--cached",
        "--others",
        "--exclude-standard",
        "*test_*.py",
        "*_test.py",
    ],
    capture_output=True,
    text=True,
    check=False,
)
if proc.returncode != 0:
    print(f"Error: 无法枚举测试文件：{proc.stderr.strip()}", file=sys.stderr)
    sys.exit(1)
found = {
    path
    for path in proc.stdout.splitlines()
    if os.path.isfile(path) and not path.startswith("bench/tasks/")
}
if found != registered:
    missing = sorted(registered - found)
    extra = sorted(found - registered)
    print(
        f"Error: §11 测试套件登记与仓库测试文件不一致；缺失 {missing}，未登记 {extra}",
        file=sys.stderr,
    )
    sys.exit(1)
print("OK: §11 测试文件集合与显式登记套件完全一致")
PY_TESTS
PYTHONDONTWRITEBYTECODE=1 "$PYTHON_BIN" -m pytest agent-hooks/test_check_command.py agent-hooks/test_codebase_map.py scripts/test_ledger.py scripts/test_install.py bench/test_bench.py easyagy/tests/test_easyagy.py easydev/tests/test_skill_version.py easydev/tests/test_models_config.py </dev/null

echo "=== 全部自动化门禁检查通过 ==="
