#!/usr/bin/env python3
"""代码库地图：列出目录与已有顶层导出，让「复用已有实现」不靠猜命名。

只读、零依赖：优先 `git ls-files`（1 秒超时），否则限深目录遍历；跳过依赖、构建产物、
测试与生成文件，预算内优先共享目录（util / lib / service 等）。正则提取而非语法解析，
漏掉嵌套或动态定义是已知上限：需要精确索引时再升级。

用法：python3 ~/.config/agent-hooks/codebase_map.py [根目录] [--budget 2000] </dev/null
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

MAX_FILES = 2000
TOTAL_BUDGET = 0.95
GIT_TIMEOUT = 1.0
MAX_DEPTH = 4

SOURCE_EXTS = ("py", "js", "jsx", "mjs", "cjs", "ts", "tsx", "go", "rs", "rb", "java", "kt", "php", "swift", "cs")
SKIP_DIR = re.compile(
    r"(^|/)(node_modules|\.git|dist|build|out|vendor|venv|\.venv|__pycache__|coverage|\.next|target|"
    r"migrations|fixtures|tests?|__tests__|spec)(/|$)"
)
SKIP_FILE = re.compile(r"(^|/)(test_[^/]*|[^/]*(_test|\.test|\.spec|\.gen|\.min|\.d)\.[a-z]+)$")
SHARED = re.compile(r"util|helper|lib|common|shared|service|component|hook|core|model|schema|api", re.I)
SAFE_PATH = re.compile(r"[\x00-\x1f\x7f]")
NAME = re.compile(r"^(?:type\s+)?(?:[\w$]+\s+as\s+)?([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)?)$")

PATTERNS = {
    "py": (r"^(?:async\s+)?def\s+([A-Za-z]\w*)", r"^class\s+([A-Za-z]\w*)"),
    "js": (
        r"^export\s+(?:default\s+)?(?:async\s+)?(?:function\*?|class|const|let|var|interface|type|enum)\s+([A-Za-z_$][\w$]*)",
        r"^export\s*\{([^}]*)\}",
    ),
    "go": (r"^func\s+(?:\([^)]*\)\s*)?([A-Z]\w*)", r"^type\s+([A-Z]\w*)"),
    "rs": (r"^pub\s+(?:async\s+)?(?:fn|struct|enum|trait|type)\s+(\w+)",),
    "rb": (r"^\s*(?:def|class|module)\s+([A-Za-z][\w.]*)",),
    "jvm": (r"^\s*(?:public\s+)?(?:static\s+)?(?:final\s+)?(?:class|interface|enum|record)\s+(\w+)",),
}
LANG = {"py": "py", "js": "js", "jsx": "js", "mjs": "js", "cjs": "js", "ts": "js", "tsx": "js",
        "go": "go", "rs": "rs", "rb": "rb", "java": "jvm", "kt": "jvm", "swift": "jvm",
        "cs": "jvm", "php": "jvm"}


def git(root: str, timeout: float, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args], cwd=root, stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=timeout, errors="replace",
    )


def list_files(root: str, deadline: float) -> list[str]:
    def call(*args: str) -> subprocess.CompletedProcess[str]:
        timeout = max(0.05, min(GIT_TIMEOUT, deadline - time.monotonic()))
        return git(root, timeout, *args)

    try:
        # 根在仓库内即可用 git：git ls-files 在子目录里只列当前目录下、路径相对 cwd 的文件。
        top = call("rev-parse", "--show-toplevel")
        if top.returncode == 0 and Path(root).resolve().is_relative_to(Path(top.stdout.strip()).resolve()):
            listed = call("ls-files", "--cached", "--others", "--exclude-standard")
            # 返回 0 但为空说明子树内容全被忽略：仍按 git 结果返回，不能再退到 os.walk。
            if listed.returncode == 0:
                return [line for line in listed.stdout.splitlines() if line][: MAX_FILES * 5]
    except (OSError, subprocess.SubprocessError):
        pass
    # 非 git 仓库，或含未跟踪文件的独立目录：限深限量遍历，到总体时限即收手。
    found: list[str] = []
    for base, dirs, files in os.walk(root):
        depth = base[len(root):].count(os.sep)
        if depth >= MAX_DEPTH or time.monotonic() > deadline or len(found) >= MAX_FILES * 5:
            dirs[:] = []
            continue
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not SKIP_DIR.search(d + "/"))
        for name in sorted(files):
            found.append(os.path.relpath(os.path.join(base, name), root).replace(os.sep, "/"))
    return found


def names_in(path: str, text: str) -> list[str]:
    patterns = PATTERNS.get(LANG[os.path.splitext(path)[1].lstrip(".")], ())
    names: list[str] = []
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.M):
            for name in match.group(1).split(","):
                parsed = NAME.match(name.strip())
                if parsed and not parsed.group(1).startswith("_") and parsed.group(1) not in names:
                    names.append(parsed.group(1))
    return names


def build_map(root: str, budget: int, deadline: float) -> str:
    files = [
        path for path in list_files(root, deadline)
        if os.path.splitext(path)[1].lstrip(".") in SOURCE_EXTS and not SAFE_PATH.search(path)
        and not SKIP_DIR.search(path) and not SKIP_FILE.search(path)
        and not os.path.islink(os.path.join(root, path))
    ][:MAX_FILES]
    files.sort(key=lambda path: (not SHARED.search(path), path))
    per_dir: dict[str, list[list[str]]] = {}
    for path in files:
        if time.monotonic() > deadline:
            break
        try:
            with open(os.path.join(root, path), encoding="utf-8", errors="replace") as handle:
                names = names_in(path, handle.read(65536))
        except OSError:
            continue
        if names:
            per_dir.setdefault(os.path.dirname(path) or ".", []).append(names)

    lines: list[str] = []
    used = 0
    skipped = 0
    for directory, per_file in per_dir.items():
        # 同一文件的前几个导出最说明它是什么；目录里文件多就每个只取一个名字。
        names = list(dict.fromkeys(
            name for file_names in per_file for name in file_names[: 1 if len(per_file) > 8 else 3]
        ))
        line = f"{directory}/: {', '.join(names[:30])}{', ...' if len(names) > 30 else ''}"
        if used + len(line.encode()) > budget:
            skipped += 1
            continue
        lines.append(line)
        used += len(line.encode()) + 1
    if not lines:
        return ""
    tail = f"\n(另有 {skipped} 个目录未列出)" if skipped else ""
    return "代码库地图（已有实现优先复用，细节再读文件）：\n" + "\n".join(lines) + tail


def main() -> None:
    parser = argparse.ArgumentParser(description="输出精简代码库地图（目录 → 已有顶层导出）。")
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--budget", type=int, default=2000, help="目录行字节预算，默认 2000")
    args = parser.parse_args()
    text = build_map(os.path.abspath(args.root), max(args.budget, 16), time.monotonic() + TOTAL_BUDGET)
    if text:
        print(text)
    else:
        print("代码库地图：未识别到源文件导出（空仓库、语言未覆盖，或 --budget 过小）。", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
