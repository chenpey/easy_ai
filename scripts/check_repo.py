#!/usr/bin/env python3
"""仓库级静态门禁检查（由 scripts/check.sh 调用，兼容 Python 3.9+）。"""

from __future__ import annotations

import ast
import glob
import hashlib
import os
import re
import subprocess
import sys
import urllib.parse
import warnings
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import install
import models
import skill_version

SKILL_MAX_BYTES = {"easydev": 4000, "easyagy": 5300, "easyresearch": 4096}
MAX_TOTAL_BYTES = 55200
AGENTS_MAX_BYTES = 6900
COLD_PAGE_CAP = 1700
EXPECTED_APACHE_SHA256 = ("cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30")
EXPECTED_ENTRIES = {
    "dsh": "~/.dsh/AGENTS.md", "antigravity": "~/.gemini/config/AGENTS.md",
    "opencode": "~/.config/opencode/AGENTS.md",
}

FENCE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
CODE_SPAN_RE = re.compile(r"(`+)(.+?)\1")
DEF_START_RE = re.compile(r"^[ ]{0,3}\[([^\]]+)\]:[ \t]*(.*)$")
EXCLUDED_DIRS = {"node_modules", ".venv", "venv", "dist", "build", "__pycache__"}
EXCLUDED_PREFIXES = ("bench/tasks/",)


def fail(message: str) -> None:
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


def read_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        fail(f"无法读取 {path}: {exc}")
        raise AssertionError  # unreachable


def byte_size(path: str) -> int:
    return len(Path(path).read_bytes().replace(b"\r", b""))


def git_ls_files(*patterns: str) -> List[str]:
    proc = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", *patterns], capture_output=True,
        text=True, check=False,
    )
    if proc.returncode != 0:
        fail(f"git ls-files 失败：{proc.stderr.strip()}")
    return sorted(p for p in proc.stdout.splitlines() if os.path.isfile(p))


def check_skills_and_versions() -> None:
    print("=== 2. SKILL.md 体量、Frontmatter 与版本号跨文件一致性检查 ===")
    skill_versions: Dict[str, str] = {}
    for skill_file in sorted(glob.glob("*/SKILL.md")):
        skill_name = skill_file.split("/")[0]
        max_size = SKILL_MAX_BYTES.get(skill_name, 0)
        if max_size <= 0:
            fail(f"未知技能目录 {skill_name} 未设置体量上限")
        size = byte_size(skill_file)
        print(f"{skill_file} 大小: {size} 字节 (上限: {max_size} 字节)")
        if size > max_size:
            fail(f"{skill_file} 超过体量上限 ({size} > {max_size})")
        try:
            version, desc_len = skill_version.validate_skill(Path(skill_file))
        except (OSError, UnicodeError, skill_version.FrontmatterError) as exc:
            fail(str(exc))
        skill_versions[skill_name] = version
        print(f"description 长度: {desc_len} 字符 (上限 1024)")
        print(f"OK: {skill_file} frontmatter 与版本 ({version}) 校验通过")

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
    unregistered = sorted(set(skill_versions) - set(groups))
    if unregistered:
        fail(f"技能目录未登记版本来源: {unregistered}")

    errors: List[str] = []
    for project, spec in groups.items():
        versions: Dict[str, str] = {}
        for name, (path, pattern) in spec.items():
            if pattern is None:
                skill_name = path.split("/")[0]
                if skill_name not in skill_versions:
                    errors.append(f"无法在 {path} ({name}) 中提取版本号: SKILL.md 不存在")
                else:
                    versions[name] = skill_versions[skill_name]
                continue
            m = re.search(pattern, read_text(path), re.MULTILINE)
            if not m:
                errors.append(f"无法在 {path} ({name}) 中提取版本号")
            else:
                versions[name] = m.group(1)
        print(f"提取版本号 [{project}]: {versions}")
        unique = set(versions.values())
        if len(unique) != 1:
            errors.append(f"{project} 版本号不一致: {versions}")
        else:
            print(f"OK: {project} 版本号一致 -> {unique.pop()}")
    if errors:
        fail("\n".join(errors))


def _strip_fenced_code(content: str) -> str:
    out: List[str] = []
    fence: Optional[str] = None
    for line in content.splitlines():
        m = FENCE_RE.match(line)
        if fence is None:
            if m:
                fence = m.group(1)
                out.append("")
                continue
            out.append(line)
            continue
        if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
            fence = None
        out.append("")
    return "\n".join(out)


def _normalize_label(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip()).casefold()


def _unescape_md(value: str) -> str:
    return re.sub(r"\\(.)", r"\1", value)


def _scan_bracket(text: str, start: int) -> Optional[Tuple[str, int]]:
    depth, i = 1, start + 1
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
                return text[start + 1 : i], i + 1
        i += 1
    return None


def _parse_destination(text: str, pos: int) -> Optional[Tuple[str, int]]:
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
                return _unescape_md(text[pos + 1 : i]), i + 1
            i += 1
        return None
    i, depth = pos, 0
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
    return (_unescape_md(text[pos:i]), i) if depth == 0 else None


def _parse_title(text: str, pos: int) -> Optional[int]:
    if pos >= len(text) or text[pos] not in "\"'(":
        return None
    closing = {'"': '"', "'": "'", "(": ")"}[text[pos]]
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


def _is_only_title(text: str) -> bool:
    end = _parse_title(text, 0)
    return end is not None and not text[end:].strip()


def _parse_definition(lines: List[str], index: int) -> Optional[Tuple[str, str, int]]:
    m = DEF_START_RE.match(lines[index])
    if not m or m.group(1).startswith("^"):
        return None
    label = _normalize_label(m.group(1))
    if not label:
        return None
    rest = m.group(2).strip()
    consumed = index + 1
    if not rest:
        if consumed >= len(lines):
            return None
        rest = lines[consumed].lstrip(" \t")
        if not rest:
            return None
        consumed += 1
    parsed = _parse_destination(rest, 0)
    if parsed is None:
        return None
    target, pos = parsed
    tail = rest[pos:]
    if tail.strip():
        return (label, target, consumed) if _is_only_title(tail.lstrip(" \t")) else None
    if consumed < len(lines):
        title_line = lines[consumed].lstrip(" \t")
        if title_line and title_line[0] in "\"'(" and _is_only_title(title_line):
            consumed += 1
    return label, target, consumed


def _parse_inline_link(text: str, pos: int) -> Optional[Tuple[str, int]]:
    if pos >= len(text) or text[pos] != "(":
        return None
    pos += 1
    while pos < len(text) and text[pos] in " \t\r\n":
        pos += 1
    parsed = _parse_destination(text, pos)
    if parsed is None:
        return None
    dest, pos = parsed
    while pos < len(text) and text[pos] in " \t\r\n":
        pos += 1
    if pos < len(text) and text[pos] in "\"'(":
        title_end = _parse_title(text, pos)
        if title_end is None:
            return None
        pos = title_end
        while pos < len(text) and text[pos] in " \t\r\n":
            pos += 1
    return (dest, pos + 1) if pos < len(text) and text[pos] == ")" else None


def _github_slug(heading_text: str) -> str:
    out: List[str] = []
    i = 0
    while i < len(heading_text):
        if heading_text[i] == "[":
            parsed = _scan_bracket(heading_text, i)
            if parsed is not None:
                label_text, after = parsed
                if after < len(heading_text) and heading_text[after] == "(":
                    inline = _parse_inline_link(heading_text, after)
                    if inline is not None:
                        out.append(label_text)
                        i = inline[1]
                        continue
                elif after < len(heading_text) and heading_text[after] == "[":
                    ref = _scan_bracket(heading_text, after)
                    if ref is not None:
                        out.append(label_text)
                        i = ref[1]
                        continue
                out.append(label_text)
                i = after
                continue
        out.append(heading_text[i])
        i += 1
    text = re.sub(r"<[^>]+>", "", "".join(out)).strip().lower()
    text = re.sub(r"[^\w\s\u4e00-\u9fa5\-_]", "", text)
    return re.sub(r"\s+", "-", text)


def check_markdown_links() -> None:
    print("=== 3. Markdown 相对链接与 GitHub Slug 标题锚点精确检查 ===")
    docs: Dict[str, Dict[str, object]] = {}

    def load_doc(path: str) -> Dict[str, object]:
        if path in docs:
            return docs[path]
        content = _strip_fenced_code(read_text(path))
        slug_counts: Dict[str, int] = {}
        slugs = set()
        for line in content.splitlines():
            if len(line) - len(line.lstrip()) >= 4:
                continue
            stripped = line.strip()
            if stripped.startswith("#"):
                m = re.match(r"^#{1,6}\s+(.+)$", stripped)
                if m:
                    raw = re.sub(r"\s+#+$", "", m.group(1).strip())
                    base = _github_slug(raw)
                    if not base:
                        continue
                    if base in slug_counts:
                        slug_counts[base] += 1
                        slugs.add(f"{base}-{slug_counts[base]}")
                    else:
                        slug_counts[base] = 0
                        slugs.add(base)
        docs[path] = {"content": content, "slugs": slugs}
        return docs[path]

    def extract_links(path: str, content: str) -> List[str]:
        lines = [CODE_SPAN_RE.sub("x", line) for line in content.splitlines()]
        body_lines: List[str] = []
        definitions: Dict[str, str] = {}
        idx = 0
        while idx < len(lines):
            parsed = _parse_definition(lines, idx)
            if parsed is None:
                body_lines.append(lines[idx])
                idx += 1
                continue
            label, target, nxt = parsed
            definitions.setdefault(label, target)
            body_lines.extend([""] * (nxt - idx))
            idx = nxt
        body = "\n".join(body_lines)
        links: List[str] = []
        i = 0
        while i < len(body):
            ch = body[i]
            if ch == "\\" and i + 1 < len(body):
                i += 2
                continue
            if ch != "[":
                i += 1
                continue
            parsed_label = _scan_bracket(body, i)
            if parsed_label is None:
                i += 1
                continue
            label_text, after = parsed_label
            if after < len(body) and body[after] == "(":
                inline = _parse_inline_link(body, after)
                if inline is not None:
                    links.append(inline[0])
                    i = inline[1]
                else:
                    i = after
                continue
            if after < len(body) and body[after] == "[":
                ref = _scan_bracket(body, after)
                if ref is not None:
                    norm = _normalize_label(ref[0] or label_text)
                    if norm not in definitions:
                        fail(f"{path} 引用式链接定义不存在: {body[i:ref[1]]}")
                    links.append(definitions[norm])
                    i = ref[1]
                    continue
            norm = _normalize_label(label_text)
            if norm in definitions:
                links.append(definitions[norm])
            i = after
        return links

    files = [
        p
        for p in git_ls_files("*.md")
        if not p.startswith(EXCLUDED_PREFIXES)
        and not any(part in EXCLUDED_DIRS for part in p.split("/")[:-1])
    ]
    if not files:
        fail("未枚举到任何 Markdown 文件")
    for f in files:
        doc = load_doc(f)
        base_dir = os.path.dirname(f)
        for url in extract_links(f, str(doc["content"])):
            if url.startswith(("http://", "https://", "mailto:")):
                continue
            if url.startswith("file://"):
                parsed = urllib.parse.urlparse(url)
                if parsed.netloc not in ("", "localhost") or not parsed.path:
                    fail(f"{f} 不支持的 file:// 链接: {url}")
                local_path = urllib.parse.unquote(parsed.path)
                if not os.path.exists(local_path):
                    fail(f"{f} file:// 本地路径不存在: {url} -> {local_path}")
                continue
            if url.startswith("#"):
                anchor = url[1:]
                slugs = doc["slugs"]
                assert isinstance(slugs, set)
                if anchor not in slugs:
                    fail(f"{f} 内部标题锚点不存在: #{anchor} (有效锚点数: {len(slugs)})")
                continue
            file_part, _, anchor_part = url.partition("#")
            target_path = os.path.normpath(os.path.join(base_dir, file_part))
            if not os.path.exists(target_path):
                fail(f"{f} 链接目标不存在: {url} -> {target_path}")
            if anchor_part:
                target_slugs = load_doc(target_path)["slugs"]
                assert isinstance(target_slugs, set)
                if anchor_part not in target_slugs:
                    fail(f"{f} 外部文件标题锚点不存在: {url} (目标文件: {target_path})")
    print("OK: 所有 Markdown 相对链接与 GitHub Slug 标题锚点校验通过")


def check_readme_bash_blocks() -> None:
    print("=== 4. README bash 代码块语法检查 (bash -n) ===")
    for readme in ("README.md", "easydev/README.md", "easyagy/README.md", "easyresearch/README.md", "bench/README.md"):
        blocks = re.findall(r"^[ \t]*```bash\r?\n(.*?)\r?\n[ \t]*```", read_text(readme), re.DOTALL | re.MULTILINE)
        print(f"{readme}: 找到 {len(blocks)} 个 bash 代码块，正在逐个运行 bash -n 语法解析...")
        if not blocks:
            fail(f"{readme} 至少需要一个 bash 代码块（零块不得静默跳过）")
        for idx, block in enumerate(blocks, 1):
            proc = subprocess.run(["bash", "-n"], input=block, text=True, capture_output=True)
            if proc.returncode != 0:
                fail(f"{readme} 第 {idx} 个 bash 代码块语法错误:\n{proc.stderr}")
    print("OK: 所有 README bash 代码块语法均合法")


def check_models_example() -> None:
    print("=== 5. 模型配置内联示例校验（共享 validator） ===")
    m = re.search(r"^```json\n(.*?)^```", read_text("easydev/README.md"), re.DOTALL | re.MULTILINE)
    if not m:
        fail("easydev/README.md 未找到 json 代码块")
    try:
        block = models.parse_json_text(m.group(1))
        models.validate_config(block)
    except models.ConfigError as exc:
        fail(f"easydev/README.md 内联示例校验失败: {exc}")
    dev_p = None if block["developer"]["model"] == "inherit" else block["developer"]["model"].split("/", 1)[0]
    rev_p = None if block["reviewer"]["model"] == "inherit" else block["reviewer"]["model"].split("/", 1)[0]
    if dev_p is None or rev_p is None:
        fail("内联示例的开发与审查角色应为具体供应商，不能用 inherit 演示跨供应商")
    if dev_p == rev_p:
        fail("内联示例的开发与审查角色应分属不同供应商")
    print("OK: easydev/README.md 内联示例符合共享模型 schema 与跨供应商角色")


def check_python_static() -> None:
    print("=== 6. Python 脚本静态检查（含 Python 3.9 兼容） ===")
    errors: List[str] = []
    match_type = getattr(ast, "Match", None)

    def pos(exc: object) -> str:
        lineno = getattr(exc, "lineno", None)
        return f" (line {lineno})" if lineno else ""

    def has_bit_or(node: ast.AST) -> bool:
        return any(isinstance(n, ast.BinOp) and isinstance(n.op, ast.BitOr) for n in ast.walk(node))

    for path in git_ls_files("*.py"):
        source = read_text(path)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", SyntaxWarning)
                warnings.filterwarnings("error", message=r"invalid escape sequence.*", category=DeprecationWarning)
                tree = ast.parse(source, filename=path)
                compile(source, path, "exec", flags=0, dont_inherit=True)
        except (SyntaxWarning, DeprecationWarning) as exc:
            errors.append(f"{path} 编译期告警（如非法转义序列）{pos(exc)}: {exc}")
            continue
        except SyntaxError as exc:
            errors.append(f"{path} 语法错误{pos(exc)}: {exc}")
            continue

        future_ann = any(
            isinstance(n, ast.ImportFrom) and n.module == "__future__" and any(a.name == "annotations" for a in n.names)
            for n in tree.body
        )
        if match_type is not None and any(isinstance(n, match_type) for n in ast.walk(tree)):
            errors.append(f"{path} 使用 Python 3.10+ match 语法（仓库承诺 3.9+）")

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", None)
                if name == "zip" and any(kw.arg == "strict" for kw in node.keywords):
                    errors.append(f"{path}{pos(node)} 使用 Python 3.10+ zip(strict=)（仓库承诺 3.9+）")
            if future_ann:
                continue
            anns: List[Optional[ast.AST]] = []
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                anns.append(node.returns)
                anns.extend(
                    a.annotation
                    for a in list(node.args.posonlyargs) + list(node.args.args) + list(node.args.kwonlyargs)
                )
                if node.args.vararg is not None:
                    anns.append(node.args.vararg.annotation)
                if node.args.kwarg is not None:
                    anns.append(node.args.kwarg.annotation)
            elif isinstance(node, ast.AnnAssign):
                anns.append(node.annotation)
            if any(a is not None and has_bit_or(a) for a in anns):
                errors.append(f"{path}{pos(node)} 注解使用 X | Y 却缺 from __future__ import annotations（Python 3.9 不兼容）")
    if errors:
        fail("\n".join(errors))
    print("OK: 全部 Python 文件语法、编译期告警与 Python 3.9 兼容检查通过")


def check_manifest_and_licenses() -> None:
    print("=== 7. 清单、合成体与许可协议完整性检查 ===")
    manifest = install.load_manifest("scripts")
    if manifest["rules"]["compose"]["entries"] != EXPECTED_ENTRIES:
        fail("rules.compose.entries 必须恰为 dsh/antigravity/opencode 三个规则入口")
    skills = manifest["skills"]
    if set(skills) != set(SKILL_MAX_BYTES):
        fail(f"skills 必须恰为 {sorted(SKILL_MAX_BYTES)}")
    for name, spec in skills.items():
        expected_link = f"~/.gemini/config/skills/{name}"
        if spec["links"] != [expected_link]:
            fail(f"技能 {name} 的 links 必须恰为 Antigravity 入口 {expected_link}")
    print("OK: sync-manifest.json 合法，声明三宿主规则入口与 Antigravity 技能链接")

    for path in ("LICENSE", "easyresearch/LICENSE"):
        data = Path(path).read_bytes().replace(b"\r\n", b"\n")
        digest = hashlib.sha256(data).hexdigest()
        if digest != EXPECTED_APACHE_SHA256:
            fail(f"{path} 不是官方 Apache-2.0 原文 (sha256={digest} != {EXPECTED_APACHE_SHA256})")
    print("OK: LICENSE 与 easyresearch/LICENSE 均为官方 Apache-2.0 原文")


def check_boundaries_and_redlines() -> None:
    print("=== 8. 边界与预算一致性检查 ===")
    errors: List[str] = []
    limits: Dict[str, Optional[int]] = {}
    for label in ("AGENTS.md", "easydev/references/standalone.md"):
        m = re.search(r"同一问题累计修复\s*(\d+)\s*次仍未解决", read_text(label))
        if not m:
            errors.append(f"无法从 {label} 提取修复次数上限（措辞变了就同步更新本门禁）")
            limits[label] = None
        else:
            limits[label] = int(m.group(1))
    if any(v is None for v in limits.values()) or len(set(limits.values())) != 1:
        errors.append(f"修复次数上限不一致或缺失：{limits}")
    else:
        print(f"OK: 修复次数上限一致 -> {next(iter(limits.values()))}（{len(limits)} 处）")

    dedup_terms = ("codebase_map.py", "改前不跑既有测试", "断言可观察行为", "仅系统边界防错", "低代价模糊需求", "一眼能懂的直接写法", "3 次仍失败",)
    for path in (
        "easydev/SKILL.md", "easydev/references/roles.md", "easydev/references/role-dev.md",
        "easydev/references/role-review.md", "easydev/references/role-design.md",
    ):
        body = read_text(path)
        for term in dedup_terms:
            if term in body:
                errors.append(f"{path} 又复述了常驻规则中的 {term!r}；请改为引用 AGENTS.md")

    for gate_doc in ("easydev/references/gate.md", "easydev/references/role-design.md"):
        if "终审由外部设计方执行" not in read_text(gate_doc):
            errors.append(f"{gate_doc} 缺少 gate 第二处例外（终审由外部设计方执行）披露")
    if "终审由外部设计方执行" in read_text("easydev/references/design.md"):
        errors.append("easydev/references/design.md 复述了 gate 两处例外；改为链接 role-design.md")
    for doc in ("easydev/SKILL.md", "easydev/README.md", "easydev/references/gate.md", "easydev/references/triage.md"):
        if "重大外部契约/持久数据影响" not in read_text(doc):
            errors.append(f"{doc} 缺少 gate 对重大外部契约/持久数据影响的排除条件")

    canonical_ladder = ("不做无人要求的 → 复用仓库已有实现与模式 → 标准库/平台能力 → " "已装依赖（不为少写几行引新依赖）→ 一眼能懂的直接写法（以理解与修改成本衡最小代码）")
    if canonical_ladder not in read_text("AGENTS.md"):
        errors.append("AGENTS.md 缺少规范选型减量阶梯")
    for doc in ["easydev/SKILL.md", *sorted(glob.glob("easydev/references/*.md"))]:
        if canonical_ladder in read_text(doc):
            errors.append(f"{doc} 复述了选型减量阶梯；请改为链接 AGENTS.md §5")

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
        body = read_text(path)
        for needle in needles:
            if needle not in body:
                errors.append(f"{path} 缺少核心红线短语: {needle!r}")

    role_boundary = ("不重做分流", "不派子任务", "不重置预算", "不直接向用户提问")
    for role_doc in ("easydev/references/role-dev.md", "easydev/references/role-review.md", "easydev/references/role-design.md"):
        body = read_text(role_doc)
        for needle in role_boundary:
            if needle not in body:
                errors.append(f"{role_doc} 缺少子代理共同边界: {needle!r}")

    retry_re = re.compile(
        r"(?:超时|限流)[^。；\n]{0,12}(?:重试|重连|再试|重新派发)"
        r"|(?:重试|重连)[^。；\n]{0,6}[0-9一二两三四五六七八九十]+\s*次"
        r"|(?:派发|分派)[^。；\n]{0,4}(?:再试|重派|重新派发)"
    )
    for path in ["easydev/SKILL.md", *sorted(glob.glob("easydev/references/*.md"))]:
        if path.endswith("references/environment.md"):
            continue
        for hit in retry_re.finditer(read_text(path)):
            errors.append(f"{path} 自定派发重试口径：{hit.group(0)!r}，应链接 environment.md#分派与生效核对")

    headings = set(re.findall(r"^## ([0-9]+)\.", read_text("AGENTS.md"), re.MULTILINE))
    for path in ["easydev/SKILL.md", "easydev/README.md", *sorted(glob.glob("easydev/references/*.md"))]:
        body = read_text(path)
        for num in re.findall(r"§\s*([0-9]+)", body):
            if num not in headings:
                errors.append(f"{path} 引用了不存在的 AGENTS.md §{num}")
        for bad in re.finditer(r"§\s*[^0-9\s]", body):
            errors.append(f"{path} § 引用须用 ASCII 数字（{bad.group(0)!r}）")

    if errors:
        fail("\n".join(errors))
    print("OK: gate 口径、单源定义、§ 引用与核心安全/测试红线检查通过")


def check_ratchets() -> None:
    print("=== 9. 规则文档总量棘轮 ===")
    s = "easydev/SKILL.md"
    r = "easydev/references/"
    all_rule_files = [s, *sorted(glob.glob(r + "*.md"))]
    total = sum(byte_size(p) for p in all_rule_files)
    print(f"规则文档总字节: {total} (棘轮上限: {MAX_TOTAL_BYTES})")
    if total > MAX_TOTAL_BYTES:
        fail(f"规则文档总量超过棘轮 ({total} > {MAX_TOTAL_BYTES})")

    scenarios = {
        "quick 单写": (SKILL_MAX_BYTES["easydev"], [s]), "quick 无全局规则": (6100, [s, r + "standalone.md"]),
        "normal 并发": (24500, [s, r + "triage.md", r + "engineering.md", r + "workspace.md", r + "roles.md", r + "environment.md", r + "parallel.md"]),
        "full 并发": (41200, [s, r + "triage.md", r + "engineering.md", r + "workspace.md", r + "roles.md", r + "environment.md", r + "parallel.md", r + "full.md", r + "design.md", r + "review.md"]),
        "角色索引": (900, [r + "roles.md"]), "子代理 developer": (1300, [r + "role-dev.md"]),
        "子代理 reviewer": (2650, [r + "role-review.md"]), "子代理 designer": (900, [r + "role-design.md"]),
    }
    cold_pages = {r + "clarify.md", r + "debug.md", r + "gate.md", r + "easyagy.md", r + "audit.md", r + "untrusted-code.md"}

    errors: List[str] = []
    for name, (cap, paths) in scenarios.items():
        missing = [p for p in paths if not os.path.exists(p)]
        if missing:
            errors.append(f"场景 {name} 引用了不存在的文件 {missing}")
            continue
        used = sum(byte_size(p) for p in paths)
        print(f"场景闭包字节: {name} {used} (棘轮上限: {cap}, 文件 {len(paths)} 个)")
        if used > cap:
            errors.append(f"场景 {name} 超过棘轮 ({used} > {cap})")

    for path in sorted(cold_pages):
        if not os.path.exists(path):
            errors.append(f"冷路径单页不存在：{path}")
            continue
        used = byte_size(path)
        if used > COLD_PAGE_CAP:
            errors.append(f"冷路径单页 {path} 超过上限 ({used} > {COLD_PAGE_CAP})")

    registered = {p for _, paths in scenarios.values() for p in paths} | cold_pages
    unregistered = sorted({r + f for f in os.listdir(r) if f.endswith(".md")} - registered)
    if unregistered:
        errors.append(f"以下引用未登记到任何场景或冷路径：{unregistered}")

    agents_bytes = byte_size("AGENTS.md")
    base_bytes = byte_size("agent-rules/base.md")
    print(f"常驻规则字节: AGENTS.md {agents_bytes}、base.md {base_bytes} (棘轮上限: {AGENTS_MAX_BYTES})")
    if agents_bytes > AGENTS_MAX_BYTES or base_bytes > AGENTS_MAX_BYTES:
        errors.append(f"常驻规则超过棘轮 (AGENTS.md {agents_bytes} / base.md {base_bytes} > {AGENTS_MAX_BYTES})")

    for profile in sorted(glob.glob("agent-rules/profiles/*.md")):
        name = Path(profile).stem
        if name == "default":
            composed_bytes = agents_bytes
        else:
            proc = subprocess.run(
                [sys.executable, "scripts/install.py", "--compose", "--profile", name], capture_output=True,
                check=False,
            )
            if proc.returncode != 0:
                errors.append(f"无法合成 profile {name}: {proc.stderr.decode('utf-8', 'replace')}")
                continue
            composed_bytes = len(proc.stdout.replace(b"\r", b""))
        print(f"常驻规则字节: install.py --compose --profile {name} {composed_bytes} (棘轮上限: {AGENTS_MAX_BYTES})")
        if composed_bytes > AGENTS_MAX_BYTES:
            errors.append(f"合成体 {name} 超过常驻棘轮 ({composed_bytes} > {AGENTS_MAX_BYTES})")

    changelog = read_text("easydev/CHANGELOG.md")
    for cap in (SKILL_MAX_BYTES["easydev"], MAX_TOTAL_BYTES):
        if not re.search(rf"(^|[^0-9]){cap}([^0-9]|$)", changelog):
            errors.append(f"easydev/CHANGELOG.md 未记录当前上限 {cap}")

    if errors:
        fail("\n".join(errors))
    print(f"OK: 规则文档总量与常驻规则未超棘轮 ({total} ≤ {MAX_TOTAL_BYTES}、AGENTS.md 与合成体 ≤ {AGENTS_MAX_BYTES})")


def check_test_registry(registered_tests: Sequence[str]) -> None:
    expected = set(registered_tests)
    found = {p for p in git_ls_files("*test_*.py", "*_test.py") if not p.startswith("bench/tasks/")}
    if found != expected:
        fail(f"测试套件登记与仓库测试文件不一致；缺失 {sorted(expected - found)}，未登记 {sorted(found - expected)}")
    print("OK: 测试文件集合与显式登记套件完全一致")


def main(argv: Sequence[str]) -> int:
    os.chdir(ROOT)
    if len(argv) >= 2 and argv[1] == "--check-tests":
        check_test_registry(argv[2:])
        return 0
    check_skills_and_versions()
    check_markdown_links()
    check_readme_bash_blocks()
    check_models_example()
    check_python_static()
    check_manifest_and_licenses()
    check_boundaries_and_redlines()
    check_ratchets()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
