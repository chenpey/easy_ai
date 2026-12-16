#!/usr/bin/env python3
"""Pre-execution guardrail shared across AI coding harnesses (Python 3.9+ compatible).

Enforces deterministic rules from AGENTS.md / antigravity.md:
- Non-interactive stdin closure (`</dev/null`, on the pipeline head only) & blocking interactive
  command denial; commands that provably do not read stdin are exempt (a trailing path argument for
  `grep`/`rg`/`sed`/`awk`/`jq`, read-only `git` subcommands, `pytest`). A `</dev/null` on a later pipe
  stage that reads stdin severs the pipe there and is denied outright (`stdin.pipe_truncated`) — a
  misplaced redirect has exactly one fix, so it never asks the user. A top-level stdin hit carries
  the full repaired command in `reason` and `fixed_command` (hosts that can rewrite the tool input,
  i.e. Pi, apply it after re-checking); recursive fragments never get a top-level rewrite.
- High-impact Git / destructive `rm -rf` confirmation (`force_ask`); recursive deletes are
  auto-allowed only for bounded rebuildable targets (temp dirs, cache/build outputs, empty dirs,
  clean `.gitignore`d trees, clean tracked files). A leading `~` is expanded against HOME before
  classifying unless the command reassigns HOME or runs as another user; extra user-owned delete
  prefixes live in `~/.config/agent-hooks/allow.json` (`rm_allow_prefixes`, see `_rm_allow_prefixes`)
- User-owned `confirm_exempt` list (`allow.json`, rule ids / `category` / `category.*` / `*`) turns
  matching `force_ask` rules into allow + one audit line in `~/.cache/agent-hooks/audit.jsonl`
  (see `_confirm_exempt`); missing/broken config never relaxes anything, `budget.ledger_extend` and
  all `deny` rules are never exempted
- Secret / credential scanning on writes, commands, `.env` reads and `git commit` staged diffs (`deny` / `force_ask`)
- Publish / cloud destroy confirmation (`force_ask`)
- Hard timeout enforcement on network / probe commands (`deny`)
- Shell `sleep` prohibition on Antigravity (`deny`)
- Sensitive credential directory access confirmation (`force_ask`)
- Inline `python -c` / `node -e` literal pre-filter for `.env` and credential paths (`force_ask`)
- `ledger.py extend` (budget cap raise) confirmation (`force_ask`)

Boundary: this is a static command guard, not a bash interpreter. Interpreter-mediated
effects (`python3 -c "import shutil; ..."`, a freshly written script) cannot be
enumerated by regex; OS-level sandboxing is the backstop for those (see README).
The inline-script rule only matches literal `.env` / credential paths in the command's
arguments — string concatenation, base64, indirect imports and `-`/heredoc-fed scripts
stay outside the guard.
Each decision carries a machine-readable `rule_id` and `category` for routing and
false-positive statistics.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import time
from typing import Iterable, List, NamedTuple, Optional, Tuple


class Decision(NamedTuple):
    decision: str
    reason: str
    rule_id: str
    category: str
    # 可直接执行的修复版命令；宿主支持改写入参时用它替换原命令，否则只写进 reason 供模型照抄。
    fixed_command: str = ""


# Pi 宿主自动修正 `</dev/null` 写法的轮次上限：每轮都按修好的命令重算，收敛不了就交回原判定。
PI_FIX_ROUNDS = 8


def _deny(reason: str, rule_id: str, category: str) -> Decision:
    return Decision("deny", reason, rule_id, category)


def _ask(reason: str, rule_id: str, category: str) -> Decision:
    return Decision("force_ask", reason, rule_id, category)


# Order matters: longer/specific tokens first.
QUOTED_STR_RE = re.compile(r"'[^']*'|\"(?:\\.|[^\"])*\"")

SECRET_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("Private Key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub Token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b")),
    ("GitHub Fine-grained PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("Stripe Key", re.compile(r"\bsk_(?:live|test)_[A-Za-z0-9]{20,}\b")),
    ("API Secret Key", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}\b")),
    ("Slack Token", re.compile(r"\bxox[bp]-[A-Za-z0-9-]{10,}\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    (
        "数据库连接串",
        re.compile(
            r"\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis|amqp|mssql)"
            r"://[^\s:/@\"']+:[^\s@/\"']+@[^\s\"']+"
        ),
    ),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
    ("Bearer Token", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{20,}", re.IGNORECASE)),
    (
        "高熵令牌",
        re.compile(
            r"(?i)\b(?:password|passwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key)"
            r"\b\s*[:=]\s*[\"']([A-Za-z0-9+/=_-]{24,})[\"']"
        ),
    ),
)

# 高熵模式先按占位词与香农熵过滤，避免把示例值当凭据。
ENTROPY_LABELS = {"高熵令牌"}
PLACEHOLDER_VALUE_RE = re.compile(
    r"(?i)^(?:your[-_]?|example|changeme|placeholder|dummy|sample|xxx|\*+)"
)
ENV_FILE_RE = re.compile(
    r"(?:^|/)\.env(?:\.(?!example$|sample$|template$|dist$)[A-Za-z0-9_.-]+)?$"
)

SECRET_PLACEHOLDERS = {
    "AKIAIOSFODNN7EXAMPLE",
}

INTERACTIVE_CMDS = {
    "less",
    "more",
    "vim",
    "vi",
    "nano",
    "emacs",
    "htop",
    "script",
    "telnet",
    "ftp",
}

# 只读查询类子命令：不接受 stdin 输入（`--stdin`、裸 `-` 与 `cat-file` 批处理另按非豁免处理）。
# 它们被豁免 `stdin.missing`，否则 `git status` 这类高频只读命令会被逼着结尾贴 `</dev/null`。
# `shortlog` 不在豁免里：非 TTY 且不带修订参数时它从 stdin 读 `git log` 输出，会挂到超时。
GIT_READ_SUBCMDS = {
    "status",
    "diff",
    "log",
    "show",
    "branch",
    "rev-parse",
    "rev-list",
    "grep",
    "ls-files",
    "blame",
    "config",
    "remote",
    "tag",
    "describe",
    "reflog",
    "ls-tree",
    "cat-file",
    "merge-base",
    "for-each-ref",
}

# grep/rg/sed/awk/jq 中带值的选项：其后的 token 是值，不能当作模式或路径。
# 刻意只收无歧义的：`-E`/`-v`/`-i` 这类在 sed 与 grep 里含义不同（布尔 vs 取值），进来会把
# 模式当成选项值而漏掉真实路径，宁可少跳一步。
SEARCH_VALUE_FLAGS = (
    "-e", "-f", "-g", "-m", "-A", "-B", "-C", "-d", "-t", "-T",
    "--regexp", "--file", "--glob", "--iglob", "--type", "--type-not",
    "--encoding", "--max-depth", "--max-count", "--include", "--exclude",
    "--exclude-dir", "--context", "--after-context", "--before-context", "--delimiter",
)


NO_STDIN_CMDS = {
    "cd",
    "pushd",
    "popd",
    "export",
    "unset",
    "alias",
    "mkdir",
    "rmdir",
    "rm",
    "unlink",
    "pkill",
    "pgrep",
    "touch",
    "cp",
    "mv",
    "ln",
    "chmod",
    "chown",
    "ls",
    "pwd",
    "echo",
    "printf",
    "true",
    "false",
    "test",
    "[",
    "[[",
    "which",
    "basename",
    "dirname",
    "realpath",
    "date",
    "uname",
    "whoami",
    "id",
    "printenv",
    "sleep",
    "kill",
    "find",
    "stat",
    "du",
    "df",
    "ps",
    "lsof",
    "tree",
    "for",
    "while",
    "until",
    "if",
    "case",
    "do",
    "then",
    "else",
    "elif",
    "fi",
    "done",
    "esac",
}

# 这些命令的每个位置参数都是输入文件；带模式/表达式的 grep/sed/awk/jq/rg 不在此列。
FILE_OPERAND_CMDS = {
    "cat",
    "head",
    "tail",
    "wc",
    "sort",
    "uniq",
    "cut",
    "diff",
    "comm",
    "paste",
    "nl",
    "od",
    "xxd",
    "base64",
    "shasum",
    "sha256sum",
    "md5sum",
    "iconv",
    "strings",
    "column",
    "fold",
    "file",
}

# 读取这些命令的文件参数等同于读取文件内容，`.env` 因此需要确认。
ENV_READ_CMDS = FILE_OPERAND_CMDS | {"source", "."}
# 带模式/脚本参数的工具：跳过首个位置参数后，其余路径参数同样按文件读取对待。
ENV_SEARCH_CMDS = {"grep", "egrep", "fgrep", "rg", "sed", "awk", "jq"}
# 以 stdin 为输入的命令：`cmd | grep x </dev/null` 会用 /dev/null 覆盖管道连接、读到 EOF，
# 静默产出空结果（`env | grep -i '^PI_' </dev/null` 恒为空）。
STDIN_FILTER_CMDS = FILE_OPERAND_CMDS | ENV_SEARCH_CMDS | {"tr", "tee", "xargs"}

# 只看 `</dev/null`：`< file`/`<<<`/`<<EOF`/`<&-` 是有意换输入；`N</dev/null` 是别的 FD。
STDIN_DEVNULL_RE = re.compile(r"(?<![<>&0-9])0?<\s*/dev/null(?=$|[\s;|&)<>])")

# `rtk` 是原生命令的代理：`rtk git commit` 实际执行 `git commit`，必须解包后按真实命令判定。
PREFIX_WRAPPERS = {"sudo", "env", "command", "exec", "nohup", "nice", "time", "xargs", "rtk"}
XARGS_VALUE_FLAGS = ("-n", "-I", "-P", "-L", "-s", "-d", "-E", "-a")
# `-n` 是 sudo 的布尔开关（非交互），不在带值集合里；`nice -n` 才带值。
SUDO_VALUE_FLAGS = ("-u", "-g", "-h", "-p", "-r", "-t", "-C", "-D", "-R", "-T", "-U")
ENV_VALUE_FLAGS = ("-u", "-C", "-S", "--unset", "--chdir")
GIT_VALUE_OPTS = ("--git-dir", "--work-tree", "--namespace", "--super-prefix")
# `git commit` options whose value is not a pathspec; the value must not trigger the worktree scan.
COMMIT_VALUE_OPTS = (
    "-m",
    "-F",
    "-c",
    "-C",
    "-u",
    "--message",
    "--file",
    "--author",
    "--date",
    "--cleanup",
    "--pathspec-from-file",
)

SENSITIVE_DIR_RE = re.compile(
    r"(?:~|\$\{?HOME\}?|/Users/[^/\s\"']+|/home/[^/\s\"']+)/\."
    r"(?:ssh|aws|gnupg|netrc|docker|kube|git-credentials|npmrc|pypirc|config/(?:gh|gcloud))(?:/|\b|\s|$)"
)

# 内联脚本（`python -c` / `node -e`）只做字面量预筛：参数里直接出现 `.env` 文件或敏感
# 凭据路径才提示确认，不做 AST 分析；不解析开关簇与紧贴写法（`-c<code>`/`-pe`/`--print=`
# 等都按普通参数扫），少一层解析就少一类绕过面。字符串拼接、base64、间接 import、
# `-`/heredoc 送进来的脚本都在静态守卫边界之外。
# python 解释器里“取值型”选项：跳过其值，否则 `-X dev ledger.py` 会认错脚本位置。
PY_INTERP_VALUE_FLAGS = ("-X", "-W", "-Q")
# `(?<![\w.])` 排除 `process.env` / `os.environ`；`(?![A-Za-z0-9_])` 排除 `.envrc` 这类同前缀文件；
# 模板后缀与 ENV_FILE_RE 同样豁免，避免把示例文件当凭据。
INLINE_ENV_LITERAL_RE = re.compile(
    r"(?<![\w.])\.env(?!\.(?:example|sample|template|dist)\b)(?![A-Za-z0-9_])"
)
# `ledger.py extend` 是预算上限的唯一扩口，须由用户授权。
LEDGER_SCRIPT_NAME = "ledger.py"

# `rm -rf` 的可重建目标：临时目录与缓存/构建产物，删掉后可由脚本或包管理器重建。
RM_DISPOSABLE_DIRS = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".nox",
    ".cache",
    ".next",
    ".nuxt",
    ".svelte-kit",
    ".turbo",
    ".vite",
    ".parcel-cache",
    ".output",
    ".eggs",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    "target",
    "out",
    "htmlcov",
    "coverage",
    "scratch",
}
RM_TEMP_ROOTS = ("/tmp", "/var/tmp", "/private/tmp", "/private/var/tmp")
RM_MACOS_TMP_RE = re.compile(r"^/(?:private/)?var/folders/[^/]+/[^/]+/T/.+")
RM_TEMP_NAME_RE = re.compile(r"^(?:\.?(?:tmp|temp))(?:[-_.].*)?$")
# `$VAR`、通配符与花括号展开的实际目标无法在 hook 侧静态确定，一律按高危处理。
# 前导 `~` 不在此列：它在 HOME 未被命令改写时是确定值，由 `_expand_rm_target` 展开后再分类。
RM_EXPANSION_RE = re.compile(r"[$`*?\[\]{}]")
# 用户声明的递归删除白名单（绝对目录前缀）；文件缺失、损坏或条目越界一律视为空，只收紧不放宽。
RM_ALLOW_CONFIG = "~/.config/agent-hooks/allow.json"
# `confirm_exempt` 放行的 force_ask 不再弹窗，改写到这里留痕（一行一条 JSONL）。
AUDIT_LOG = "~/.cache/agent-hooks/audit.jsonl"
AUDIT_COMMAND_LIMIT = 300
# 预算扩口是设计上的“必须用户授权”，任何豁免写法（包括 `*`）都不能绕过它。
EXEMPT_PROTECTED_RULES = ("budget.ledger_extend",)
# 命令自己能改写 HOME / 换用户执行时，`~` 展开成什么不可静态确定（如 `HOME=/x rm -rf ~/y`）。
HOME_SHADOW_RES = (
    re.compile(r"(?:^|[\s;&|(])HOME="),
    re.compile(r"\bunset\b[^;&|\n]*\bHOME\b"),
    re.compile(
        r"\benv\s+(?:-(?=\s|$)|-[A-Za-z]*i[A-Za-z]*(?=\s|$)|-S(?=\s|$)|-u(?=\s|$)"
        r"|--ignore-environment\b|--unset\b)"
    ),
    re.compile(r"\b(?:sudo|doas|su|login|newgrp)\b"),
    re.compile(r"\b(?:ba|z|k|da)?sh\s+-[A-Za-z]*l[A-Za-z]*\b"),
)
# 引号/转义里的 `~` 不会被 shell 展开：整段按未知处理，避免 hook 与 shell 对同一 token 理解不一致。
QUOTED_TILDE_RE = re.compile(r"""['"\\]~(?=/|[\s;|&'"]|$)""")
# `git checkout` / `git restore` 的整仓级路径参数：丢弃范围是整棵树而非单个文件。
GIT_WHOLE_TREE_PATHS = {".", "./"}

# 允许紧贴命令词的无空格写法（`ls</dev/null`），但仍排除 `>&` / `&>` 这类输出重定向。
STDIN_REDIRECTION_RE = re.compile(r"0?<(?:&-|\s*[^\s<(&>])|<<<?")
SHORT_OPT_WITH_C_RE = re.compile(r"-[A-Za-z]*c[A-Za-z]*")


def _heredoc_starts(line: str) -> List[Tuple[str, bool]]:
    """引号感知扫描一行的 heredoc 起点，返回 [(定界符, 定界符是否带引号)]。

    单/双引号内的 `<<` 与引号外的 `#` 注释不是 heredoc 起点，因此 `echo "<<EOF"`
    不会吞掉后续行；`<<<`（herestring）也不算。
    """
    found: List[Tuple[str, bool]] = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "'":
            j = line.find("'", i + 1)
            i = n if j == -1 else j + 1
            continue
        if ch == '"':
            i += 1
            while i < n and line[i] != '"':
                i += 2 if line[i] == "\\" else 1
            i += 1
            continue
        if ch == "#" and (i == 0 or line[i - 1].isspace() or line[i - 1] in ";|&"):
            break
        if line.startswith("<<", i) and not line.startswith("<<<", i):
            j = i + 2
            if j < n and line[j] == "-":
                j += 1
            while j < n and line[j] in " \t":
                j += 1
            if j < n and line[j] in "'\"":
                quote = line[j]
                k = line.find(quote, j + 1)
                if k == -1:
                    i = j
                    continue
                found.append((line[j + 1 : k], True))
                i = k + 1
                continue
            m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", line[j:])
            if m:
                found.append((m.group(0), False))
                i = j + len(m.group(0))
                continue
        i += 1
    return found


def _strip_heredoc_bodies(cmd: str) -> Tuple[str, List[str]]:
    """移除 heredoc 正文，返回 (清理后的命令, 未加引号 heredoc 的正文)。

    正文本身不是命令，全部不留在返回的命令里；未加引号定界符的正文仍会做
    `$(...)` / 反引号替换，由调用方按隐藏命令评估，带引号定界符的正文直接丢弃。
    """
    lines = cmd.splitlines()
    if len(lines) <= 1:
        return cmd, []
    out: List[str] = []
    pending: List[Tuple[str, bool]] = []
    bodies: List[str] = []
    body: List[str] = []
    for line in lines:
        if pending:
            delimiter, quoted = pending[0]
            if line.strip() == delimiter:
                if not quoted:
                    bodies.append("\n".join(body))
                body = []
                pending.pop(0)
                continue
            body.append(line)
            continue
        out.append(line)
        pending.extend(_heredoc_starts(line))
    # 未写结束定界符时 bash 仍把余下各行当正文执行其中的替换，不能整段丢弃。
    if pending and not pending[0][1] and body:
        bodies.append("\n".join(body))
    return "\n".join(out), bodies


def _strip_comments(text: str) -> str:
    """只剔除引号外的 `#` 注释；引号内容原样保留（替换仍在其中）。"""
    result: List[str] = []
    i = 0
    n = len(text)
    in_sq = False
    in_dq = False
    while i < n:
        ch = text[i]
        if in_sq:
            result.append(ch)
            if ch == "'":
                in_sq = False
            i += 1
            continue
        if in_dq:
            result.append(ch)
            if ch == "\\" and i + 1 < n:
                result.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_dq = False
            i += 1
            continue
        if ch == "'":
            in_sq = True
        elif ch == '"':
            in_dq = True
        elif ch == "#" and (i == 0 or text[i - 1].isspace() or text[i - 1] in ";|&"):
            while i < n and text[i] != "\n":
                i += 1
            continue
        result.append(ch)
        i += 1
    return "".join(result)


def _strip_comments_and_quotes(text: str) -> str:
    """Remove single/double quoted literals and shell `#` comments outside quotes."""
    result: List[str] = []
    i = 0
    n = len(text)
    in_sq = False
    in_dq = False
    while i < n:
        ch = text[i]
        if in_sq:
            if ch == "'":
                in_sq = False
                result.append(" ")
            i += 1
            continue
        if in_dq:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == '"':
                in_dq = False
                result.append(" ")
            i += 1
            continue
        if ch == "'":
            in_sq = True
            i += 1
        elif ch == '"':
            in_dq = True
            i += 1
        elif ch == "#" and (i == 0 or text[i - 1].isspace() or text[i - 1] in ";|&"):
            while i < n and text[i] != "\n":
                i += 1
        else:
            result.append(ch)
            i += 1
    return "".join(result)


def _strip_single_quotes(text: str) -> str:
    """Blank single-quoted spans so `$(...)` / backticks inside them are not treated as commands."""
    out: List[str] = []
    i = 0
    n = len(text)
    in_dq = False
    while i < n:
        ch = text[i]
        if in_dq:
            if ch == "\\" and i + 1 < n:
                out.append(text[i : i + 2])
                i += 2
                continue
            if ch == '"':
                in_dq = False
            out.append(ch)
            i += 1
            continue
        if ch == '"':
            in_dq = True
            out.append(ch)
            i += 1
            continue
        if ch != "'":
            out.append(ch)
            i += 1
            continue
        i += 1
        while i < n and text[i] != "'":
            i += 1
        i += 1
        out.append(" ")
    return "".join(out)


def _mask_quotes(text: str) -> str:
    """Replace quoted literals with `Q` so redirections inside them are not counted."""
    return QUOTED_STR_RE.sub("Q", text)


def _mask_substitutions(text: str, placeholder: str = "S") -> str:
    """Blank unquoted `$(...)` / backtick spans so a nested redirect is not read as ours.

    `placeholder` 只影响替换后的文本：默认 `S` 把整段压成单个无意义字符（重定向类扫描用，
    调用方先过 `_mask_quotes`，所以那里根本不剩引号）；分词传 `$(_)`：保留 `$`，
    `rm -rf $(...)` 仍命中高危展开判定，且不含空白不会被 shlex 拆开。

    引号内不动：单引号里本就不发生命令替换，双引号里的替换已被 shlex 当作一个 token，
    压掉只会让 `.env` 这类字面量在参数级检查里消失（`python3 -c 'x = "$(.env)"'`）。
    """
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] in "'\"":
            quote = text[i]
            j = i + 1
            while j < n and text[j] != quote:
                j += 2 if (quote == '"' and text[j] == "\\") else 1
            j = min(j + 1, n)
            out.append(text[i:j])
            i = j
            continue
        if text.startswith("$(", i):
            depth = 1
            j = i + 2
            while j < n and depth:
                ch = text[j]
                if ch == "\\":
                    j += 2
                    continue
                if ch in "'\"":
                    # 替换内部的引号内容不参与括号计数（`$(echo ")")` 算不对深度会截错）。
                    k = j + 1
                    while k < n and text[k] != ch:
                        k += 2 if (ch == '"' and text[k] == "\\") else 1
                    j = min(k + 1, n)
                    continue
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                j += 1
            out.append(placeholder)
            i = j
            continue
        if text[i] == "`":
            j = text.find("`", i + 1)
            if j != -1:
                out.append(placeholder)
                i = j + 1
                continue
        out.append(text[i])
        i += 1
    return "".join(out)


def _iter_substitutions(text: str) -> List[str]:
    """Yield inner scripts of `$(...)` (parenthesis-balanced) and backticks."""
    found: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("$(", i):
            depth = 1
            j = i + 2
            while j < n and depth:
                if text[j] == "(":
                    depth += 1
                elif text[j] == ")":
                    depth -= 1
                j += 1
            inner = text[i + 2 : j - 1] if depth == 0 else text[i + 2 : j]
            if inner.strip():
                found.append(inner)
            i = j
            continue
        if text[i] == "`":
            j = text.find("`", i + 1)
            if j == -1:
                break
            inner = text[i + 1 : j]
            if inner.strip():
                found.append(inner)
            i = j + 1
            continue
        i += 1
    return found


def _iter_process_substitutions(text: str) -> List[str]:
    """Yield inner commands of unquoted `<( ... )` / `>( ... )` process substitutions."""
    found: List[str] = []
    i = 0
    n = len(text)
    in_sq = False
    in_dq = False
    while i < n:
        ch = text[i]
        if in_sq:
            in_sq = ch != "'"
            i += 1
            continue
        if in_dq:
            if ch == "\\":
                i += 2
                continue
            in_dq = ch != '"'
            i += 1
            continue
        if ch == "'":
            in_sq = True
            i += 1
            continue
        if ch == '"':
            in_dq = True
            i += 1
            continue
        if ch in "<>" and text.startswith("(", i + 1):
            depth = 1
            j = i + 2
            while j < n and depth:
                if text[j] == "(":
                    depth += 1
                elif text[j] == ")":
                    depth -= 1
                j += 1
            inner = text[i + 2 : j - 1] if depth == 0 else text[i + 2 : j]
            if inner.strip():
                found.append(inner)
            i = j
            continue
        i += 1
    return found


# 重定向 token：`> out`、`2>&1`、`&> out`、`&>> out`。目标不是输入文件。
# 带 `(?|&)` 分支：`_split_outside_quotes` 故意不拆 `&>`，否则 `grep foo &> /dev/null`
# 的 `/dev/null` 会被当成末位输入路径而放行一条会挂死的命令。
REDIRECT_TOKEN_RE = re.compile(r"(?:\d*|&)[<>]+")
REDIRECT_PREFIX_RE = re.compile(r"^(?:\d*|&)[<>]")
# 紧贴与等号形式的自带模式选项：`-efoo`、`-ffile`、`--regexp=foo`。
ATTACHED_PATTERN_RE = re.compile(r"^-[ef].+|^--(?:regexp|file|expression)=")


def _has_path_arg(args: List[str], cwd: str) -> bool:
    """True when some non-flag argument names an existing path, i.e. input comes from a file."""
    i = 0
    while i < len(args):
        arg = args[i]
        i += 1
        if REDIRECT_TOKEN_RE.fullmatch(arg):
            i += 1  # 重定向目标不是输入文件
            continue
        if REDIRECT_PREFIX_RE.match(arg) or arg.startswith("-"):
            continue
        if os.path.exists(arg if os.path.isabs(arg) else os.path.join(cwd, arg)):
            return True
    return False


# 自己带模式/脚本的选项：出现它们时位置参数全是路径，阈值因此可降到 1 个。
PATTERN_SOURCE_FLAGS = ("-e", "-f", "--regexp", "--file")


def _has_trailing_path_arg(args: List[str], cwd: str) -> bool:
    """`grep/rg/sed/awk/jq` 的模式/脚本是首个位置参数，路径在最后。

    位置参数 ≥2 个且末位是现存路径时，输入来自文件；只有 1 个时它是模式
    （`rg foo.txt` 不会搜索 `foo.txt`），仍按读 stdin 处理。模式由 `-e`/`-f` 显式给出时门槛降为 1。
    带值选项的值与重定向目标都不是输入文件：不跳值会把 `awk -f lib.awk` 的脚本当路径，
    不跳重定向目标会把 `grep foo > /dev/null` 的 `/dev/null` 当路径（那会放一条会挂死的命令）。
    """
    operands: List[str] = []
    skip_next = False
    pattern_supplied = False
    for arg in args:
        if skip_next:
            skip_next = False
            continue
        if REDIRECT_TOKEN_RE.fullmatch(arg):
            skip_next = True
            continue
        if arg in SEARCH_VALUE_FLAGS:
            skip_next = True
            pattern_supplied = pattern_supplied or arg in PATTERN_SOURCE_FLAGS
            continue
        if ATTACHED_PATTERN_RE.match(arg):
            pattern_supplied = True
            continue
        if arg.startswith("-") or REDIRECT_PREFIX_RE.match(arg):
            continue
        operands.append(arg)
    if len(operands) < (1 if pattern_supplied else 2):
        return False
    last = operands[-1]
    return os.path.exists(last if os.path.isabs(last) else os.path.join(cwd, last))


def _git_reads_stdin(args: List[str], cwd: str) -> bool:
    """`git` 的只读查询子命令不读 stdin；`--stdin`、裸 `-` 与 `cat-file --batch` 会读。

    `git config -e`、`git tag -a`（无 `-m`/`-F`）会开门户编辑器，但那是读 tty 不是读 stdin，
    要求 `</dev/null` 既拦不住也不变安全，故仍按只读豁免：编辑器类命令由 `INTERACTIVE_CMDS`
    （显式 `vim`/`less` 等）与 OS 沙箱兜底。
    """
    _, sub_idx = _split_git_global_args(cwd, args)
    if sub_idx >= len(args):
        return True
    sub, rest = args[sub_idx], args[sub_idx + 1 :]
    if sub not in GIT_READ_SUBCMDS:
        return True
    if any(a in ("--stdin", "-") or a.startswith("--stdin=") for a in rest):
        return True
    return sub == "cat-file" and any(a.startswith("--batch") for a in rest)


def _needs_stdin_closure(base: str, args: List[str], cwd: str) -> bool:
    """True 表示该命令可能读 stdin，必须显式封闭；只在能证明「不读 stdin」时返回 False。"""
    if base in ENV_SEARCH_CMDS:
        return not _has_trailing_path_arg(args, cwd)
    if base in FILE_OPERAND_CMDS:
        return not _has_path_arg(args, cwd)
    if base == "git":
        return _git_reads_stdin(args, cwd)
    # `pytest -s` / `--capture=no` 关掉捕获，被测代码调 `input()` 会读继承的 stdin。
    if base == "pytest" or args[:2] == ["-m", "pytest"]:
        return any(
            a in ("-s", "--capture=no")
            or (a.startswith("-") and not a.startswith("--") and "s" in a)
            for a in args
        )
    return True


def _pipe_redirect_label(seg: str) -> str:
    """返回这段会因 `</dev/null` 截断管道的 stdin 过滤命令名；没有则返回空串。

    检测前先剥注释：`grep fix # </dev/null` 的 `#` 之后是注释，不是重定向。
    归属命令由 `_unwrap_prefixes` 解析（`/usr/bin/xargs`、`sudo -u x grep`、`env LANG=C xargs`
    都能落到真实命令）；只有 `xargs` 例外——它是 `PREFIX_WRAPPERS`，剥前缀后看不见，但它自己读 stdin。
    扫全部 token 会把参数里的同名文件（`npm run sort`、`node x.js file`）也算成归属命令。
    """
    cleaned = _strip_comments(seg)
    if not STDIN_DEVNULL_RE.search(_mask_substitutions(_mask_quotes(cleaned))):
        return ""
    tokens = _tokenize(cleaned)
    seg_base, _, _, _ = _unwrap_prefixes(tokens)
    if seg_base in STDIN_FILTER_CMDS:
        return seg_base
    return next((b for b in map(os.path.basename, tokens) if b == "xargs"), "")


def _close_head_stage(stmt: str) -> str:
    r"""把 `</dev/null` 插到首段末尾（管道最左一条命令之后），返回可直接执行的写法。

    只改需要的位置：其余字符（含行尾空白与后续 `&&` 分隔）原样保留。尾段已有 `</dev/null` 时，
    先用 `_drop_late_stage_redirect` 只删过滤命令上的误贴，再给首段补封闭；删除不安全就返回空串。
    字符串重写无法精确落位的情形一律返回空串（调用方退回通用提示，不给出会改错语义的命令）：
    行内注释（会插进注释里）、反引号（`_split_outside_quotes` 不跟踪它，插入点可能落进替换内部）、
    `\` 续行（插入后反斜杠改义）。
    """
    if _strip_comments(stmt) != stmt or "`" in _strip_single_quotes(stmt):
        return ""
    stages = _split_outside_quotes(stmt, ("|",))
    if STDIN_DEVNULL_RE.search("|".join(stages[1:])):
        fixed = _drop_late_stage_redirect(stmt)
        if not fixed:
            return ""
        stmt = fixed
        stages = _split_outside_quotes(stmt, ("|",))
    head = stages[0]
    if re.search(r"(?<!\\)\\\s*$", head):
        return ""
    cut = len(head.rstrip())
    return f"{stmt[:cut]} </dev/null{stmt[cut:]}"


def _drop_late_stage_redirect(stmt: str) -> str:
    """去掉管道非首段的 `</dev/null`，保留其余字符；不能确认删得安全时返回空串。

    检测在掩码后的文本上做，删除却要落在原文：引号或命令替换里也可能有同形的 `</dev/null`
    （如 `head "</dev/null" </dev/null`），原文命中数多于掩码命中数时说明有这种伪重定向，
    直接 sub 会误删参数，宁可退回通用提示、不做自动改写。
    """
    if _strip_comments(stmt) != stmt or "`" in _strip_single_quotes(stmt):
        return ""
    stages = _split_outside_quotes(stmt, ("|",))
    if len(stages) < 2:
        return ""
    pieces: List[str] = []
    pos = 0
    changed = False
    for idx, stage in enumerate(stages):
        start = stmt.find(stage, pos)
        if start < 0:
            return ""
        pieces.append(stmt[pos:start])
        pos = start + len(stage)
        if idx == 0:
            pieces.append(stage)
            continue
        if not _pipe_redirect_label(stage):
            pieces.append(stage)
            continue
        masked = _mask_substitutions(_mask_quotes(stage))
        if len(list(STDIN_DEVNULL_RE.finditer(stage))) != len(
            list(STDIN_DEVNULL_RE.finditer(masked))
        ):
            return ""
        pieces.append(re.sub(r"[ \t]*" + STDIN_DEVNULL_RE.pattern, "", stage))
        changed = True
    if not changed:
        return ""
    pieces.append(stmt[pos:])
    return "".join(pieces)


def _split_outside_quotes(text: str, seps: Tuple[str, ...]) -> List[str]:
    """Split `text` on separators in `seps` outside quotes, ignoring `2>&1` / `>&2` / `&>`."""
    parts: List[str] = []
    buf: List[str] = []
    i = 0
    n = len(text)
    in_sq = False
    in_dq = False
    depth = 0
    ordered_seps = sorted(seps, key=len, reverse=True)

    while i < n:
        ch = text[i]
        if in_sq:
            buf.append(ch)
            if ch == "'":
                in_sq = False
            i += 1
            continue
        if in_dq:
            buf.append(ch)
            if ch == "\\" and i + 1 < n:
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_dq = False
            i += 1
            continue
        if ch == "'":
            in_sq = True
            buf.append(ch)
            i += 1
            continue
        if ch == '"':
            in_dq = True
            buf.append(ch)
            i += 1
            continue

        # Do not treat `2>&1` / `&>` / `3<&0` as a statement separator.
        if text[i : i + 2] in ("<&", ">&", "&>"):
            buf.append(text[i : i + 2])
            i += 2
            continue

        if ch == "\\" and i + 1 < n:
            # 转义字符（`\(`、`\;`）是字面量，不参与括号计数也不当分隔符。
            buf.append(text[i : i + 2])
            i += 2
            continue

        if ch in "()":
            # 括号分组内部不按 seps 拆分，整组交给 _unwrap_group 递归处理。
            depth = depth + 1 if ch == "(" else max(depth - 1, 0)
            buf.append(ch)
            i += 1
            continue

        matched_sep = None
        for sep in (ordered_seps if depth == 0 else ()):
            if text.startswith(sep, i):
                # Avoid splitting `|` when it's `||` if `||` is not in seps.
                if sep == "|" and text.startswith("||", i):
                    continue
                matched_sep = sep
                break
        if matched_sep:
            parts.append("".join(buf))
            buf = []
            i += len(matched_sep)
            continue

        buf.append(ch)
        i += 1

    parts.append("".join(buf))
    return [p for p in parts if p.strip()]


def _tokenize(segment: str) -> List[str]:
    """按 shell 规则分词；未加引号的 `$(...)` / 反引号先压成一个不含空白的占位。

    不压的话 `f=$(ls -t x | head -1)` 会被 shlex 拆成 `['f=$(ls', '-t', ...]`，紧随的 `-t`
    被 `_unwrap_prefixes` 当成命令名，看不出它只是个赋值。代价是替换里的文本对参数级检查
    （如 `.env` 字面量）不可见：`cat $(echo .env)` 不再命中 `.env` 读取提示。
    """
    try:
        return shlex.split(_mask_substitutions(segment, "$(_)"))
    except ValueError:
        return segment.split()


def _unwrap_group(text: str) -> str:
    """剥掉包住整条语句的 `( ... )` / `{ ... }` 外壳，保留其后原本的重定向等尾部。"""
    stripped = text.strip()
    opener = stripped[:1]
    if opener not in ("(", "{"):
        return text
    closer = ")" if opener == "(" else "}"
    # 等长挖空引号内容，使下标与原文对齐，避免括号里的引号干扰配对。
    masked = QUOTED_STR_RE.sub(lambda m: " " * len(m.group(0)), stripped)
    depth = 0
    for i, ch in enumerate(masked):
        if ch == opener:
            depth += 1
        elif ch == closer:
            depth -= 1
            if depth == 0:
                inner = stripped[1:i].strip().rstrip(";").strip()
                return f"{inner} {stripped[i + 1 :]}".strip()
    return text


def _unwrap_prefixes(tokens: List[str]) -> Tuple[str, List[str], bool, bool]:
    """Strip env assignments and wrappers; also report bare `env` (environment dump)."""
    i = 0
    has_timeout = False
    env_from = None
    while i < len(tokens):
        tok = tokens[i]
        # 子 shell `(cmd ...)`、花括号组 `{ cmd; }` 与取反 `! cmd` 的记号前缀不是命令名。
        stripped = tok.lstrip("({!}")
        if stripped != tok:
            if not stripped:
                i += 1
                continue
            tokens[i] = tok = stripped
        if REDIRECT_TOKEN_RE.fullmatch(tok):
            # 独立的重定向符：紧跟其后的 token 是重定向目标，不是命令。
            i += 2 if i + 1 < len(tokens) else 1
            continue
        if REDIRECT_PREFIX_RE.match(tok):
            i += 1
            continue
        if "=" in tok and not tok.startswith("-") and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tok):
            i += 1
            continue
        base = os.path.basename(tok)
        if base in ("timeout", "gtimeout"):
            has_timeout = True
            i += 1
            # Skip flags like `-k 1` or `-s TERM` and the duration arg.
            while i < len(tokens) and tokens[i].startswith("-"):
                if tokens[i] in ("-k", "-s", "--kill-after", "--signal") and i + 1 < len(tokens):
                    i += 2
                else:
                    i += 1
            if i < len(tokens):
                i += 1
            continue
        if base in PREFIX_WRAPPERS:
            i += 1
            while i < len(tokens) and tokens[i].startswith("-"):
                value_flag = tokens[i].split("=", 1)[0]
                if base == "sudo" and tokens[i] in SUDO_VALUE_FLAGS and i + 1 < len(tokens):
                    i += 2
                elif base == "nice" and tokens[i] == "-n" and i + 1 < len(tokens):
                    i += 2
                elif base == "xargs" and tokens[i] in XARGS_VALUE_FLAGS and i + 1 < len(tokens):
                    i += 2
                elif base == "env" and value_flag in ENV_VALUE_FLAGS:
                    i += 1 if "=" in tokens[i] or i + 1 >= len(tokens) else 2
                else:
                    i += 1
            if base == "env":
                env_from = i
            continue
        if base in ("do", "then", "else", "elif"):
            # 控制流关键字不是命令，真实命令在它后面。
            i += 1
            continue
        return base, tokens[i + 1 :], has_timeout, False
    env_dump = False
    if env_from is not None:
        rest = tokens[env_from:]
        env_dump = not any(token in ("--help", "-h", "--version") for token in rest)
        index = 0
        while index < len(rest):
            token = rest[index]
            if REDIRECT_TOKEN_RE.fullmatch(token):
                index += 2
                continue
            if REDIRECT_PREFIX_RE.match(token) or token.startswith("-"):
                index += 1
                continue
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", token):
                index += 1
                continue
            env_dump = False
            break
    return "", [], has_timeout, env_dump


def _shannon_entropy(value: str) -> float:
    """Shannon entropy in bits per character; used to skip low-randomness placeholders."""
    counts: dict = {}
    for char in value:
        counts[char] = counts.get(char, 0) + 1
    length = len(value)
    return -sum((n / length) * math.log2(n / length) for n in counts.values())


def scan_secrets(texts: Iterable[str], location: str, rule_id: str, category: str) -> Optional[Decision]:
    """Scan texts for high-confidence secret patterns without echoing matched secret."""
    for text in texts:
        if not text:
            continue
        for label, pattern in SECRET_PATTERNS:
            for m in pattern.finditer(text):
                if m.group(0) in SECRET_PLACEHOLDERS:
                    continue
                if label in ENTROPY_LABELS:
                    value = m.group(1)
                    if PLACEHOLDER_VALUE_RE.match(value) or _shannon_entropy(value) < 3.5:
                        continue
                return Decision(
                    "deny",
                    f"检测到疑似敏感凭据（{label}）位于 {location}，已阻断以防泄露（§4）。",
                    rule_id,
                    category,
                )
    return None


def _split_git_global_args(cwd: str, args: List[str]) -> Tuple[str, int]:
    """跳过 `git` 的全局选项，返回 (子命令实际工作目录, 子命令下标)。

    `-C` 的相对路径按前一次 `-C` 的结果逐次拼接，与 Git 自身的处理顺序一致。
    """
    target_cwd = cwd
    i = 0
    while i < len(args):
        if args[i] in ("-C", "-c") and i + 1 < len(args):
            if args[i] == "-C":
                target_cwd = args[i + 1] if os.path.isabs(args[i + 1]) else os.path.join(target_cwd, args[i + 1])
            i += 2
        elif args[i] in GIT_VALUE_OPTS and i + 1 < len(args):
            i += 2
        elif args[i].startswith("-"):
            i += 1
        else:
            break
    return target_cwd, i


def _has_force_flag(args: List[str]) -> bool:
    """`--force` 或单横线短选项簇里的 `f`；双横线参数中的字母 f（如 `--exclude=eff`）不算。"""
    return any(a == "--force" or (a.startswith("-") and not a.startswith("--") and "f" in a) for a in args)


def _scan_git_commit_diff(cwd: str, args: List[str]) -> Optional[Decision]:
    """Scan staged (and `-a` / path-specified) diffs before `git commit`."""
    target_cwd, i = _split_git_global_args(cwd, args)

    # `commit` subcommand args follow `commit`.
    commit_args = args[i + 1 :] if i < len(args) and args[i] == "commit" else []
    has_all = False
    has_path = False
    j = 0
    while j < len(commit_args):
        arg = commit_args[j]
        if arg in COMMIT_VALUE_OPTS:
            j += 2
            continue
        if REDIRECT_TOKEN_RE.fullmatch(arg):
            j += 2
            continue
        if REDIRECT_PREFIX_RE.match(arg):
            j += 1
            continue
        if arg.startswith("-") and not arg.startswith("--"):
            # 短选项簇按字符解析：带值选项的值可紧贴（`-mmsg`）或占用下一个参数（`-m msg`）。
            flags = arg[1:]
            value_at = next((k for k, c in enumerate(flags) if c in "mFcCu"), len(flags))
            if "a" in flags[:value_at]:
                has_all = True
            j += 2 if value_at == len(flags) - 1 else 1
            continue
        elif arg == "--all":
            has_all = True
        elif not arg.startswith("-"):
            has_path = True
        j += 1

    diff_cmds = [["git", "-C", target_cwd, "diff", "--cached"]]
    if has_all or has_path:
        diff_cmds.append(["git", "-C", target_cwd, "diff"])

    for dcmd in diff_cmds:
        proc = subprocess.run(
            dcmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=4, check=False
        )
        if proc.returncode == 0 and proc.stdout:
            added = "\n".join(
                line[1:]
                for line in proc.stdout.splitlines()
                if line.startswith("+") and not line.startswith("+++")
            )
            hit = scan_secrets([added], "git 待提交变更", "secret.commit_diff", "secret")
            if hit:
                return hit
    return None


def _git_staged_only(sub_args: List[str]) -> bool:
    """`git restore --staged` 只动暂存区（可逆），未带 `--worktree` 时不碰工作区。"""
    staged = worktree = False
    for arg in sub_args:
        if arg == "--staged":
            staged = True
        elif arg == "--worktree":
            worktree = True
        elif arg.startswith("-") and not arg.startswith("--"):
            staged = staged or "S" in arg[1:]
            worktree = worktree or "W" in arg[1:]
    return staged and not worktree


def _git_wide_discard(sub: str, sub_args: List[str]) -> bool:
    """是否整仓级丢弃工作区修改：`-f` 或整仓路径；`restore --staged` 例外。"""
    if sub == "restore" and _git_staged_only(sub_args):
        return False
    return _has_force_flag(sub_args) or _git_whole_tree_path(sub_args)


def _git_whole_tree_path(sub_args: List[str]) -> bool:
    """`. `、`./`、`:/` 等整仓级路径参数（`--` 前后的位置参数都计入）。"""
    return any(
        arg in GIT_WHOLE_TREE_PATHS or arg.startswith(":/")
        for arg in sub_args
        if not arg.startswith("-")
    )


def _check_git_action(args: List[str], cwd: str) -> Optional[Decision]:
    """Return a Decision for git subcommands, or None when no rule applies."""
    _, i = _split_git_global_args(cwd, args)
    if i >= len(args):
        return None

    sub = args[i]
    sub_args = args[i + 1 :]

    # commit 只落本地、不影响远端，不触发确认；仅保留提交前的密钥扫描。
    if sub == "commit":
        return _scan_git_commit_diff(cwd, args)

    if sub == "push":
        return _ask("执行 `git push` 须经用户明确要求或确认（§7）。", "git.push", "git")

    if sub == "reset" and "--hard" in sub_args:
        return _ask("执行 `git reset --hard` 会丢弃未提交改动，请确认（§1）。", "git.reset_hard", "git")

    if sub == "clean":
        has_force = _has_force_flag(sub_args)
        has_dry = any(
            a == "--dry-run" or (a.startswith("-") and not a.startswith("--") and "n" in a)
            for a in sub_args
        )
        if has_force and not has_dry:
            return _ask("执行 `git clean -f` 会永久删除未跟踪文件，请确认（§1）。", "git.clean_force", "git")

    # 单文件丢弃与切分支可逆，只有整仓级丢弃（`.`/`./`/`:/`/`-f`）才需确认。
    if sub in ("checkout", "restore") and _git_wide_discard(sub, sub_args):
        return _ask(
            f"执行 `git {sub}` 整仓丢弃工作区修改不可逆，请确认（§1）。", "git.discard_wide", "git"
        )

    if sub == "stash" and any(a in ("drop", "clear") for a in sub_args):
        return _ask("执行 `git stash drop/clear` 不可逆，请确认（§1）。", "git.stash_drop", "git")

    if sub == "branch" and "-D" in sub_args:
        return _ask("执行 `git branch -D` 会强制删除分支，请确认（§1）。", "git.branch_delete", "git")

    return None


def _rel_subpath(path: str, root: str) -> Optional[str]:
    """Return relative path when `path` is strictly inside `root`, else None."""
    try:
        rel = os.path.relpath(path, root)
    except ValueError:
        return None
    if rel in (".", "..") or rel.startswith(".." + os.sep):
        return None
    return rel


def _is_temp_subpath(resolved_path: str) -> bool:
    """True when `resolved_path` is strictly inside a system/user temporary directory."""
    posix = resolved_path.replace(os.sep, "/")
    if RM_MACOS_TMP_RE.match(posix):
        return True
    sys_tmp = tempfile.gettempdir()
    roots = set(RM_TEMP_ROOTS)
    for candidate in (sys_tmp, os.path.realpath(sys_tmp)):
        if candidate and candidate != os.sep:
            roots.add(candidate)
    return any(_rel_subpath(resolved_path, r) is not None for r in roots)


def _run_git_ro(repo_root: str, git_args: List[str]) -> Optional[subprocess.CompletedProcess[str]]:
    """Run a read-only git query with short timeout; returns None on error/timeout."""
    try:
        return subprocess.run(
            ["git", "-C", repo_root, *git_args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _is_git_safe_rm_target(target_real: str, exists: bool, is_dir: bool) -> bool:
    """In Git repos, allow `.gitignore`-only targets and clean tracked single files."""
    probe = target_real if (exists and is_dir) else os.path.dirname(target_real)
    while probe and not os.path.isdir(probe):
        parent = os.path.dirname(probe)
        if parent == probe:
            break
        probe = parent
    if not probe or not os.path.isdir(probe):
        return False

    top = _run_git_ro(probe, ["rev-parse", "--show-toplevel"])
    if top is None or top.returncode != 0:
        # Outside a Git repo, deleting an existing single file/symlink inside cwd is bounded.
        return exists and not is_dir

    repo_root = os.path.realpath(top.stdout.strip())
    repo_rel = _rel_subpath(target_real, repo_root)
    if repo_rel is None:
        return False
    repo_rel_posix = repo_rel.replace(os.sep, "/")
    if ".git" in repo_rel_posix.split("/"):
        return False

    ign = _run_git_ro(repo_root, ["check-ignore", "-q", "--", repo_rel_posix])
    if ign is None:
        return False
    if ign.returncode == 0:
        if not is_dir:
            return True
        ls = _run_git_ro(repo_root, ["ls-files", "--", repo_rel_posix])
        st = _run_git_ro(repo_root, ["status", "--porcelain", "--untracked-files=all", "--", repo_rel_posix])
        return (
            ls is not None and ls.returncode == 0 and not ls.stdout.strip()
            and st is not None and st.returncode == 0 and not st.stdout.strip()
        )

    if exists and not is_dir:
        ls = _run_git_ro(repo_root, ["ls-files", "--", repo_rel_posix])
        st = _run_git_ro(repo_root, ["status", "--porcelain", "--", repo_rel_posix])
        return (
            ls is not None and ls.returncode == 0 and bool(ls.stdout.strip())
            and st is not None and st.returncode == 0 and not st.stdout.strip()
        )
    return False


def _tilde_expansion_shadowed(cmd: str) -> bool:
    return any(rx.search(cmd) for rx in HOME_SHADOW_RES)


def _expand_rm_target(target: str, tilde_known: bool) -> Optional[str]:
    """展开确定的前导 `~`；`~user`/`~+`/`~-`、HOME 被改写或取不到 HOME 时返回 None（按高危处理）。"""
    if target == "~" or target.startswith("~/"):
        if not tilde_known:
            return None
        home = os.path.expanduser("~")
        if not home or home.startswith("~"):
            return None
        return home if target == "~" else os.path.join(home, target[2:])
    if target.startswith("~"):
        return None
    return target


def _allow_config() -> dict:
    """读取本机 `allow.json`；缺失、损坏或非对象一律视为空（不放松任何判定）。"""
    try:
        with open(os.path.expanduser(RM_ALLOW_CONFIG), "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _confirm_exempt(rule_id: str) -> bool:
    """`confirm_exempt` 命中：精确规则、`category`、`category.*` 或 `*`（保护规则永不免）。"""
    if rule_id in EXEMPT_PROTECTED_RULES:
        return False
    entries = _allow_config().get("confirm_exempt")
    if not isinstance(entries, list):
        return False
    category = rule_id.split(".", 1)[0]
    for item in entries:
        if not isinstance(item, str):
            continue
        name = item.strip()
        if name and (name == rule_id or name in (category, category + ".*", "*")):
            return True
    return False


def _audit_exempt(decision: Decision, cmd: str, cwd: str) -> None:
    """豁免的 force_ask 记一行审计，替代弹窗留痕；日志写失败静默，不影响判定结果。"""
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "rule_id": decision.rule_id,
        "category": decision.category,
        "cwd": cwd,
        "command": cmd[:AUDIT_COMMAND_LIMIT],
    }
    try:
        path = os.path.expanduser(AUDIT_LOG)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _apply_confirm_exempt(
    decision: Optional[Decision],
    cmd: str,
    cwd: str,
    pending_audits: Optional[List[Tuple[Decision, str, str]]] = None,
) -> Optional[Decision]:
    if decision is None or decision.decision != "force_ask" or not _confirm_exempt(decision.rule_id):
        return decision
    if pending_audits is None:
        _audit_exempt(decision, cmd, cwd)
    else:
        pending_audits.append((decision, cmd, cwd))
    return None


def _flush_exempt_audits(pending_audits: List[Tuple[Decision, str, str]]) -> None:
    """把一轮评估收集到的豁免审计统一落盘（Pi 多轮自动修正只保留最终放行那一轮的记录）。"""
    for decision, cmd, cwd in pending_audits:
        _audit_exempt(decision, cmd, cwd)


def _rm_allow_prefixes() -> Tuple[str, ...]:
    """读取 `rm_allow_prefixes`：绝对目录前缀，删其内部跳过确认；`~` 按当前 HOME 展开。"""
    raw = _allow_config().get("rm_allow_prefixes")
    if not isinstance(raw, list):
        return ()
    home_real = os.path.realpath(os.path.expanduser("~"))
    prefixes: List[str] = []
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            continue
        expanded = os.path.expanduser(item.strip())
        if not os.path.isabs(expanded) or RM_EXPANSION_RE.search(expanded):
            continue
        resolved = os.path.realpath(expanded).rstrip("/") or "/"
        parts = [p for p in resolved.split("/") if p]
        # 拒绝 `/`、`$HOME` 自身或其祖先、以及顶层单段目录：范围过大等于废掉这条规则。
        if len(parts) < 2 or resolved == home_real or _rel_subpath(home_real, resolved) is not None:
            continue
        if SENSITIVE_DIR_RE.search(resolved):
            continue
        prefixes.append(resolved)
    return tuple(prefixes)


def _rm_target_is_disposable(target: str, cwd: str, tilde_known: bool = True) -> bool:
    """临时目录、缓存/构建产物、空目录、`.gitignore` 干净目录、干净受控单文件、白名单前缀可放行。"""
    if not target:
        return False
    expanded = _expand_rm_target(target, tilde_known)
    if expanded is None or RM_EXPANSION_RE.search(expanded):
        return False
    target = expanded
    raw_parts = [p for p in target.split("/") if p and p != "."]
    if not raw_parts or raw_parts[-1] == ".." or ".git" in raw_parts:
        return False

    raw_trailing_slash = target.endswith("/")
    joined = target if os.path.isabs(target) else os.path.join(cwd, target)
    trimmed = joined.rstrip("/") or "/"

    try:
        st = os.lstat(trimmed)
        exists = True
        is_link = stat.S_ISLNK(st.st_mode)
        is_dir = stat.S_ISDIR(st.st_mode)
    except OSError:
        exists = False
        is_link = False
        is_dir = False

    if is_link and raw_trailing_slash:
        return False
    if is_link:
        target_real = os.path.join(os.path.realpath(os.path.dirname(trimmed)), os.path.basename(trimmed))
    else:
        target_real = os.path.realpath(trimmed)

    if ".git" in target_real.replace(os.sep, "/").split("/"):
        return False
    if SENSITIVE_DIR_RE.search(target) or SENSITIVE_DIR_RE.search(target_real):
        return False
    if any(_rel_subpath(target_real, p) is not None for p in _rm_allow_prefixes()):
        return True  # 白名单只覆盖前缀内部：删前缀目录本身仍须确认
    if _is_temp_subpath(target_real):
        return True

    cwd_real = os.path.realpath(cwd)
    rel = _rel_subpath(target_real, cwd_real)
    if rel is None:
        return False
    rel_parts = rel.replace(os.sep, "/").split("/")
    if any(p in RM_DISPOSABLE_DIRS or RM_TEMP_NAME_RE.match(p) for p in rel_parts):
        return True

    if is_dir and os.path.exists(os.path.join(trimmed, ".git")):
        return False
    if exists and is_dir:
        try:
            with os.scandir(trimmed) as it:
                if next(it, None) is None:
                    return True
        except OSError:
            return False

    return _is_git_safe_rm_target(target_real, exists=exists, is_dir=is_dir)


def _describe_rm_target(target: str, cwd: str, tilde_known: bool) -> str:
    """确认提示里的目标摘要（原始写法 → 解析路径 + 类型），让用户知道到底要删什么。"""
    expanded = _expand_rm_target(target, tilde_known)
    if expanded is None:
        return f"`{target}`（含无法静态确定的展开）"
    joined = expanded if os.path.isabs(expanded) else os.path.join(cwd, expanded)
    resolved = os.path.realpath(joined)
    try:
        st = os.lstat(joined.rstrip("/") or "/")
    except OSError:
        kind = "不存在"
    else:
        if stat.S_ISLNK(st.st_mode):
            kind = "符号链接"
        elif stat.S_ISDIR(st.st_mode):
            kind = "目录"
        else:
            kind = "文件"
    shown = f"`{target}`" if resolved == target else f"`{target}` → `{resolved}`"
    return f"{shown}（{kind}）"


def _check_rm_force(args: List[str], cwd: str, tilde_known: bool = True) -> Optional[Decision]:
    # `-r`/`-R` 本身就是递归删除；`-f` 只关掉交互提示，不能作为放行依据。
    has_r = any(a == "--recursive" or (a.startswith("-") and not a.startswith("--") and ("r" in a or "R" in a)) for a in args)
    if not has_r:
        return None

    targets: List[str] = []
    skip_next = False
    after_double_dash = False
    for arg in args:
        if skip_next:
            skip_next = False
        elif REDIRECT_TOKEN_RE.fullmatch(arg):
            skip_next = True  # 重定向目标不是删除目标
        elif REDIRECT_PREFIX_RE.match(arg):
            continue
        elif arg == "--":
            after_double_dash = True  # 此后连 `-x` 也是删除目标
        elif arg.startswith("-") and not after_double_dash:
            continue
        else:
            targets.append(arg)

    # 全部目标都是可控安全路径才放行，防止 `rm -rf .tmp-a /etc` 夹带。
    if targets and all(_rm_target_is_disposable(t, cwd, tilde_known) for t in targets):
        return None
    reason = "执行递归删除 `rm -r`/`rm -rf` 属于不可逆高危操作，请确认（§1）。"
    if targets:
        shown = "、".join(_describe_rm_target(t, cwd, tilde_known) for t in targets[:3])
        if len(targets) > 3:
            shown += f" 等共 {len(targets)} 个目标"
        reason = f"{reason}目标：{shown}"
    return _ask(reason, "destructive.rm_rf", "destructive")


def _check_find_delete(args: List[str]) -> Optional[Decision]:
    """`find -delete` 与 `-exec rm` 等同批量删除，不能因不写 rm 就放行。"""
    for index, arg in enumerate(args):
        if arg == "-delete" or (arg in ("-exec", "-execdir") and index + 1 < len(args)):
            follow = os.path.basename(args[index + 1]) if arg != "-delete" else ""
            if arg == "-delete" or follow in ("rm", "rmdir", "shred"):
                return _ask(
                    "`find -delete` / `-exec rm` 会批量删除文件，请确认（§1）。",
                    "destructive.find_delete",
                    "destructive",
                )
    return None


def _check_network_timeout(cmd: str, args: List[str], has_timeout_wrapper: bool) -> Optional[Decision]:
    if has_timeout_wrapper:
        return None
    if cmd == "curl":
        if any(a == "-m" or a.startswith("-m") and a[2:].isdigit() or a == "--max-time" or a.startswith("--max-time=") for a in args):
            return None
        return _deny(
            "网络命令 `curl` 必须显式设置全流程硬超时（如 `-m 10` / `--max-time 10` 或外层 `timeout`/`gtimeout`）（§2）。",
            "network.timeout",
            "network",
        )
    if cmd == "wget":
        if any(a in ("-T", "--timeout") or a.startswith("--timeout=") for a in args):
            return None
        return _deny(
            "网络命令 `wget` 必须显式设置硬超时（如 `-T 10` 或外层 `timeout`/`gtimeout`）（§2）。",
            "network.timeout",
            "network",
        )
    if cmd in ("ssh", "scp"):
        return _deny(
            f"远程命令 `{cmd}` 必须在外层加硬超时（如 `gtimeout` 或 `timeout`）（§2）。",
            "network.timeout",
            "network",
        )
    if cmd == "nc":
        if any(a in ("-w", "-G") for a in args):
            return None
        return _deny(
            "网络探测 `nc` 必须设置超时（`-w <秒>` 或外层 `timeout`/`gtimeout`）（§2）。",
            "network.timeout",
            "network",
        )
    if cmd == "ping":
        if any(a == "-c" or a.startswith("-c") and a[2:].isdigit() for a in args):
            return None
        return _deny(
            "`ping` 必须指定 `-c <次数>` 或外层 `timeout`/`gtimeout`，否则会无限阻塞（§2）。",
            "network.timeout",
            "network",
        )
    return None


RELEASE_VALUE_FLAGS = {
    "kubectl": {
        "-n", "--namespace", "--context", "--kubeconfig", "-f", "--filename",
        "-l", "--selector", "--field-selector", "--server",
    },
    "helm": {"-n", "--namespace", "--kube-context", "--kubeconfig"},
    "aws": {"--profile", "--region", "--output", "--query", "--endpoint-url"},
    "docker": {"-H", "--host", "--context", "--config"},
    "terraform": {"-chdir", "-var", "-var-file", "-target", "-lock-timeout", "-parallelism"},
    "npm": {"--registry", "--tag", "--access", "--otp", "--userconfig"},
    "yarn": {"--registry", "--tag", "--access", "--otp"},
    "pnpm": {"--registry", "--tag", "--access", "--otp"},
}


def _positionals(args: List[str], value_flags: set) -> List[str]:
    """忽略选项及其取值，返回位置参数（如 `kubectl -n prod delete` 中的 `delete`）。"""
    out: List[str] = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            out.extend(item for item in args[i + 1 :] if not item.startswith("-"))
            break
        if arg in value_flags and i + 1 < len(args):
            i += 2
            continue
        if arg.startswith("-"):
            i += 1
            continue
        out.append(arg)
        i += 1
    return out


def _is_dry_run(args: List[str]) -> bool:
    """`--dry-run=none` 会真正执行，只有裸开关与 client/server/true 才免确认。"""
    return any(
        arg == "--dry-run" or arg in ("--dry-run=client", "--dry-run=server", "--dry-run=true")
        for arg in args
    )


def _check_release_action(base: str, args: List[str]) -> Optional[Decision]:
    """发布、镜像推送与云资源销毁属不可逆对外操作，须确认。"""
    if _is_dry_run(args):
        return None
    positional = _positionals(args, RELEASE_VALUE_FLAGS.get(base, set()))
    if base == "docker" and positional[:2] in (
        ["system", "prune"],
        ["volume", "prune"],
        ["image", "prune"],
        ["builder", "prune"],
    ):
        return _ask(
            f"`docker {' '.join(positional[:2])}` 会批量删除本地镜像/卷，请确认（§1）。",
            "infra.prune",
            "infra",
        )

    publish = base in ("npm", "yarn", "pnpm", "cargo") and positional[:1] == ["publish"]
    publish = publish or (base == "twine" and positional[:1] == ["upload"])
    publish = publish or (base == "gem" and positional[:1] == ["push"])
    publish = publish or (base == "docker" and positional[:1] == ["push"])
    if publish:
        return _ask(
            f"`{base} {' '.join(positional[:2])}` 属不可逆对外操作，请确认（§1/§7）。",
            "publish.registry",
            "publish",
        )

    destroy = base in ("terraform", "kubectl", "helm") and positional[:1] in (["destroy"], ["delete"], ["uninstall"])
    destroy = destroy or (base == "aws" and positional[:2] in (
        ["ec2", "terminate-instances"], ["rds", "delete-db-instance"], ["s3", "rb"], ["cloudformation", "delete-stack"],
    ))
    if destroy:
        return _ask(
            f"`{base} {' '.join(positional[:2])}` 会销毁基础设施资源，请确认（§1）。",
            "infra.destroy",
            "infra",
        )
    return None


PATTERN_VALUE_OPTS = {"-e", "--regexp", "-f", "--file", "--expression"}


def _env_file_arg(base: str, args: List[str]) -> Optional[str]:
    """Return the first `.env*` path argument, skipping explicit pattern/script options."""
    if base not in ENV_SEARCH_CMDS:
        return next((arg for arg in args if ENV_FILE_RE.search(arg)), None)
    candidates: List[str] = []
    pattern_given = False
    index = 0
    while index < len(args):
        arg = args[index]
        if REDIRECT_TOKEN_RE.fullmatch(arg):
            index += 2
            continue
        if REDIRECT_PREFIX_RE.match(arg):
            index += 1
            continue
        if arg in PATTERN_VALUE_OPTS:
            pattern_given = True
            index += 2  # 选项与其后的模式/脚本值都不是路径
            continue
        if ATTACHED_PATTERN_RE.match(arg):
            pattern_given = True
            index += 1
            continue
        candidates.append(arg)
        index += 1
    if not pattern_given:
        for position, arg in enumerate(candidates):
            if not arg.startswith("-"):
                del candidates[position]  # 首个位置参数是模式/脚本，不是文件
                break
    return next((arg for arg in candidates if ENV_FILE_RE.search(arg)), None)


def _printenv_dumps(args: List[str]) -> bool:
    if any(arg in ("--help", "-h", "--version") for arg in args):
        return False
    index = 0
    while index < len(args):
        arg = args[index]
        if REDIRECT_TOKEN_RE.fullmatch(arg):
            index += 2
            continue
        if REDIRECT_PREFIX_RE.match(arg) or arg.startswith("-"):
            index += 1
            continue
        return False
    return True


def _ledger_extend(base: str, args: List[str]) -> bool:
    """识别 `ledger.py extend`（直接执行或经解释器调用）。"""
    # 重定向不是位置参数，不能让它把子命令挤出首位：操作符 `2>` 与 `>` 带空格时
    # 目标路径是独立 token，要连它一起跳过（与同文件其他重定向处理一致）。
    tokens: List[str] = []
    index = 0
    while index < len(args):
        token = args[index]
        if REDIRECT_TOKEN_RE.fullmatch(token):
            index += 2
            continue
        if REDIRECT_PREFIX_RE.match(token):
            index += 1
            continue
        tokens.append(token)
        index += 1
    if base.startswith("python"):
        while tokens and tokens[0].startswith("-"):
            takes_value = tokens[0] in PY_INTERP_VALUE_FLAGS
            tokens.pop(0)
            if takes_value and tokens:
                tokens.pop(0)
        if not tokens or os.path.basename(tokens[0]) != LEDGER_SCRIPT_NAME:
            return False
        tokens = tokens[1:]
    elif os.path.basename(base) != LEDGER_SCRIPT_NAME:
        return False
    return bool(tokens) and tokens[0] == "extend"


def _inline_code_hit(base: str, args: List[str]) -> bool:
    """解释器命令的任一参数是否直接包含 `.env` 文件或敏感凭据路径（只做字面量预筛）。

    不为 `-c`/`-e`/`-p` 维护开关簇与紧贴写法的解析：代码串、文件名、选项值一并当
    “可能的代码”扫，代价是 `python3 -m venv .env` 这类极少数命令会多问一次。
    """
    if not (base.startswith("python") or base in ("node", "nodejs")):
        return False
    return any(
        SENSITIVE_DIR_RE.search(arg) or INLINE_ENV_LITERAL_RE.search(arg)
        for arg in args
    )


def evaluate_command(
    cmd: str,
    cwd: str,
    host: str,
    check_stdin: bool = True,
    report_fix: bool = True,
    tilde_known: bool = True,
    pending_audits: Optional[List[Tuple[Decision, str, str]]] = None,
) -> Optional[Decision]:
    """Evaluate a shell command; returns a Decision (deny | force_ask) or None.

    `check_stdin=False` is used for commands whose stdin is the shell's own (command substitution),
    where the outer `</dev/null` does not apply; only deny / force_ask rules are enforced there.
    `report_fix=False` 用于递归进来的内层片段（子 shell、`sh -c`、`$(...)`）：那里拼出的修复命令只是
    内层片段，拿它替换整条命令会丢掉外层包装（`bash -c '…'`、`echo $(…)`），因此不附 `fixed_command`。
    `tilde_known=False` 表示外层已改写 HOME 或换用户执行，`~` 不再静态展开，递归片段继承该标记。
    `pending_audits` 收集 `confirm_exempt` 的审计记录；由 evaluate_payload 在最终允许执行时统一落盘，
    避免 Pi 自动修正的多轮重算重复写同一命令的豁免日志。
    """
    stripped = cmd.strip()
    if not stripped:
        return None
    tilde_known = tilde_known and not _tilde_expansion_shadowed(stripped)

    # 子 shell / 花括号组先剥外壳：否则 `(git push)` 的子命令会被解析成 `push)`。
    group_inner = _unwrap_group(stripped)
    if group_inner != stripped:
        return evaluate_command(
            group_inner,
            cwd=cwd,
            host=host,
            check_stdin=check_stdin,
            report_fix=False,
            tilde_known=tilde_known,
            pending_audits=pending_audits,
        )

    secret_hit = scan_secrets([stripped], "命令行参数", "secret.command", "secret")
    if secret_hit:
        return secret_hit

    body_stripped, unquoted_heredoc_bodies = _strip_heredoc_bodies(stripped)
    statements = _split_outside_quotes(body_stripped, ("&&", "||", "&", ";", "\n"))

    # 各语句在原文中的起点：豁免不成立时用它拼出「只改这一处的完整命令」。
    # 无 heredoc 时 body_stripped 与原文等长，直接在它上面定位；有 heredoc 时正文已被剥掉，
    # 改在原文中顺序定位——只有跨 heredoc 剥除区的语句找不到（那类语句不拼修复命令，退回通用提示）。
    fix_base = body_stripped if body_stripped == stripped else stripped
    offsets: List[int] = []
    _pos = 0
    for stmt in statements:
        _start = fix_base.find(stmt, _pos)
        offsets.append(_start)
        if _start >= 0:
            _pos = _start + len(stmt)

    best: Optional[Decision] = None
    # `stdin.pipe_truncated` 是写法错误（直接 deny，可附整条 fixed_command），但仍走低优先级通道：
    # 命中真安全/破坏性确认时只追加提示，不抢规则身份。
    weak: Optional[Decision] = None

    def record(decision: Optional[Decision]) -> None:
        nonlocal best, weak
        if decision is None:
            return
        if decision.rule_id == "stdin.pipe_truncated":
            if weak is None:
                weak = decision
            return
        decision = _apply_confirm_exempt(decision, stripped, cwd, pending_audits)
        if decision is None:
            return
        if decision.decision == "deny" or best is None:
            best = decision

    # 未加引号定界符的 heredoc 正文仍是数据，只有其中的替换会被执行。
    for heredoc_body in unquoted_heredoc_bodies:
        for inner in _iter_substitutions(heredoc_body):
            record(
                evaluate_command(
                    inner,
                    cwd=cwd,
                    host=host,
                    check_stdin=False,
                    report_fix=False,
                    tilde_known=tilde_known,
                    pending_audits=pending_audits,
                )
            )
            if best is not None and best.decision == "deny":
                return best

    for stmt_idx, stmt in enumerate(statements):
        # 链条后段的组（`cd x && (git push)`）先剥外壳再递归，组内多语句与多层括号一并覆盖。
        unwrapped = _unwrap_group(stmt)
        if unwrapped != stmt:
            record(
                evaluate_command(
                    unwrapped,
                    cwd=cwd,
                    host=host,
                    check_stdin=check_stdin,
                    report_fix=False,
                    tilde_known=tilde_known,
                    pending_audits=pending_audits,
                )
            )
            if best is not None and best.decision == "deny":
                return best
            continue
        stmt_unquoted = _strip_comments_and_quotes(stmt).strip()
        if not stmt_unquoted:
            continue

        # Hidden commands: `$(...)`、反引号与进程替换先于外层命令执行。
        probe = _strip_single_quotes(_strip_comments(stmt))
        for inner in _iter_substitutions(probe) + _iter_process_substitutions(probe):
            record(
                evaluate_command(
                    inner,
                    cwd=cwd,
                    host=host,
                    check_stdin=False,
                    report_fix=False,
                    tilde_known=tilde_known,
                    pending_audits=pending_audits,
                )
            )
            if best is not None and best.decision == "deny":
                return best

        # 注释不是语法：先剥注释再按管道切，避免注释里的 `|` / `</dev/null` 被当成命令段。
        pipe_segments = _split_outside_quotes(_strip_comments(stmt), ("|",))

        # `</dev/null` 落在管道非首段的输入型命令上，等于把上一段输出丢掉并读到 EOF。
        for seg_idx, seg in enumerate(pipe_segments):
            if seg_idx == 0:
                continue
            label = _pipe_redirect_label(seg)
            if label:
                fixed_stmt = _drop_late_stage_redirect(stmt)
                start = offsets[stmt_idx] if report_fix else -1
                fixed = (
                    fix_base[:start] + fixed_stmt + fix_base[start + len(stmt) :]
                    if fixed_stmt and start >= 0
                    else ""
                )
                if fixed:
                    hint = f"请改用：`{fixed}`。"
                elif fixed_stmt and report_fix:
                    hint = f"请改用：`{fixed_stmt.strip()}`。"
                else:
                    hint = "请去掉管道非首段的 `</dev/null`，或把它移到管道首段。"
                record(
                    _deny(
                        f"`{label}` 在管道非首段带 `</dev/null`：命令级重定向覆盖管道连接，"
                        "上一段输出被丢弃，命令只会读到空输入（静默空结果）。"
                        f"{hint}",
                        "stdin.pipe_truncated",
                        "stdin",
                    )._replace(fixed_command=fixed)
                )
                break

        for seg_idx, seg in enumerate(pipe_segments):
            tokens = _tokenize(seg)
            base, args, has_timeout, env_dump = _unwrap_prefixes(tokens)
            if env_dump or (base == "printenv" and _printenv_dumps(args)):
                record(
                    _ask(
                        "打印全部环境变量（可能含凭据），请确认（§4）。",
                        "credential.env_dump",
                        "credential",
                    )
                )
            if not base:
                continue
            # 子命令里的重定向封的是子命令自己的 stdin，不算本段已封闭。
            seg_has_stdin = bool(
                STDIN_REDIRECTION_RE.search(_mask_substitutions(_mask_quotes(seg)))
            )

            # Recursively check `sh -c` / `bash -lc` / `zsh -ec` inner script.
            if base in ("sh", "bash", "zsh"):
                c_idx = next(
                    (k for k, a in enumerate(args) if SHORT_OPT_WITH_C_RE.fullmatch(a)),
                    None,
                )
                if c_idx is not None and c_idx + 1 < len(args):
                    script = args[c_idx + 1]
                    if script == "--" and c_idx + 2 < len(args):
                        script = args[c_idx + 2]
                    record(
                        evaluate_command(
                            script,
                            cwd=cwd,
                            host=host,
                            check_stdin=check_stdin and not seg_has_stdin and seg_idx == 0,
                            report_fix=False,
                            tilde_known=tilde_known and not QUOTED_TILDE_RE.search(seg),
                            pending_audits=pending_audits,
                        )
                    )
                    if best is not None and best.decision == "deny":
                        return best

            if base in INTERACTIVE_CMDS:
                return _deny(
                    f"禁止执行可能阻塞的交互式命令 `{base}`。请改用非交互替代命令。",
                    "interactive.blocked",
                    "interactive",
                )

            if base == "top" and not any(a == "-l" or a.startswith("-l") for a in args):
                return _deny(
                    "禁止无批处理参数执行交互式 `top`（请用 `top -l 1`）。",
                    "interactive.top",
                    "interactive",
                )

            if base == "sleep" and host == "antigravity":
                return _deny(
                    "禁止使用 shell `sleep` 作为定时器或轮询，请改用 `schedule` 或响应式等待。",
                    "interactive.sleep",
                    "interactive",
                )

            timeout_err = _check_network_timeout(base, args, has_timeout)
            if timeout_err:
                return timeout_err

            # 预算上限只能由用户授权上调：主代理自己 `ledger.py extend` 等于绕开账本上限。
            if _ledger_extend(base, args):
                record(
                    _ask(
                        "`ledger.py extend` 上调设计/审查/尝试预算上限，须由用户授权后执行。",
                        "budget.ledger_extend",
                        "budget",
                    )
                )

            if _inline_code_hit(base, args):
                record(
                    _ask(
                        "内联脚本字面量直接涉及 `.env` 或敏感凭据路径，请确认（§3/§4）。",
                        "credential.inline_code",
                        "credential",
                    )
                )

            # 读取 `.env*`（示例/模板文件除外）可能暴露凭据，需确认。
            if base in ENV_READ_CMDS or base in ENV_SEARCH_CMDS:
                env_arg = _env_file_arg(base, args)
                if env_arg:
                    record(
                        _ask(
                            f"读取环境变量文件 `{env_arg}` 可能暴露凭据，请确认（§4）。",
                            "credential.env_file",
                            "credential",
                        )
                    )

            # Stdin check applies only to the head of each pipeline, using that segment's own redirects.
            # 能证明不读 stdin 的命令（带路径参数的 grep/rg/sed、git 只读子命令、pytest 等）不要求封闭。
            if check_stdin and seg_idx == 0 and base not in NO_STDIN_CMDS:
                if not seg_has_stdin and _needs_stdin_closure(base, args, cwd):
                    start = offsets[stmt_idx] if report_fix else -1
                    head_fix = _close_head_stage(stmt) if start >= 0 else ""
                    fixed = (
                        fix_base[:start] + head_fix + fix_base[start + len(stmt) :]
                        if head_fix
                        else ""
                    )
                    hint = (
                        f"请改用：`{fixed}`。"
                        if fixed
                        else "请在首段加 `</dev/null`（如 `git log </dev/null | grep fix`）。"
                    )
                    reason = (
                        f"`{base}` 没有前置输入，必须显式封闭 stdin，否则会悬空等待输入。{hint}"
                        "`</dev/null` 只能放在管道首段，放在 `| grep` 之后会把上一段输出截成空。"
                    )
                    if weak is not None:
                        # 同一语句里尾段还粘着 `</dev/null`：一并报出，否则修完一处仍是空结果。
                        # 已有完整 fixed 时不能附 weak 自己的「请改用」（那只删尾段、不含首段封闭），
                        # 两条建议并列会自相矛盾；这里只保留风险说明，完整改写以上面的 hint 为准。
                        if fixed:
                            reason = (
                                f"{reason} 另：管道非首段带 `</dev/null` 也会截断输入，"
                                "需一并去掉或移到首段。"
                            )
                        else:
                            reason = f"{reason} 另：{weak.reason}"
                    return _deny(reason, "stdin.missing", "stdin")._replace(fixed_command=fixed)

            # Sensitive credential directory check (allow `ssh -i` / `scp -i` / `ssh-add` / `ssh-keygen`).
            key_command = (base in ("ssh", "scp") and "-i" in args) or base in ("ssh-add", "ssh-keygen")
            if SENSITIVE_DIR_RE.search(seg) and not key_command:
                record(
                    _ask(
                        "命令涉及敏感凭据目录（如 `.ssh`/`.aws`/`.gnupg`），须由用户明确授权（§3）。",
                        "credential.dir",
                        "credential",
                    )
                )

            if base == "git":
                record(_check_git_action(args, cwd))
                if best is not None and best.decision == "deny":
                    return best

            if base == "rm":
                record(
                    _check_rm_force(
                        args, cwd, tilde_known and not QUOTED_TILDE_RE.search(seg)
                    )
                )

            if base == "find":
                record(_check_find_delete(args))

            record(_check_release_action(base, args))

            # Track `cd <dir>` within the same statement chain for later `git commit`.
            if base == "cd" and args and not args[0].startswith("-"):
                cwd = os.path.join(cwd, args[0]) if not os.path.isabs(args[0]) else args[0]

    if best is None:
        return weak
    if weak is not None and best.decision == "force_ask":
        # 不抢规则身份，但把写法错误一并提示，避免确认完仍是空结果。
        return best._replace(reason=f"{best.reason} 另：{weak.reason}")
    return best


def _extract_write_texts(payload: dict) -> Tuple[str, List[str]]:
    """Extract (target_path, texts) for file write/edit tools across Antigravity & Pi."""
    args = payload.get("toolCall", {}).get("args")
    if not isinstance(args, dict):
        args = payload.get("input") if isinstance(payload.get("input"), dict) else {}

    path = str(args.get("Path") or args.get("TargetFile") or args.get("path") or "目标文件")
    texts: List[str] = []
    for key in ("Content", "ReplacementContent", "Replacement", "CodeContent", "content", "newText"):
        val = args.get(key)
        if isinstance(val, str):
            texts.append(val)
    for list_key in ("ReplacementChunks", "edits"):
        chunks = args.get(list_key)
        if isinstance(chunks, list):
            for item in chunks:
                if isinstance(item, dict):
                    for sub_key in ("ReplacementContent", "newText"):
                        if isinstance(item.get(sub_key), str):
                            texts.append(item[sub_key])
    return path, texts


def _extract_command(payload: dict) -> str:
    tool_call = payload.get("toolCall")
    if isinstance(tool_call, dict):
        args = tool_call.get("args")
        if isinstance(args, dict) and isinstance(args.get("CommandLine"), str):
            return args["CommandLine"]
    tool_input = payload.get("tool_input")
    if isinstance(tool_input, dict) and isinstance(tool_input.get("command"), str):
        return tool_input["command"]
    inp = payload.get("input")
    if isinstance(inp, dict) and isinstance(inp.get("command"), str):
        return inp["command"]
    if isinstance(payload.get("command"), str):
        return payload["command"]
    return ""


def evaluate_payload(payload: dict, host: str) -> Optional[Decision]:
    tool_name = str(
        (payload.get("toolCall") or {}).get("name")
        or payload.get("toolName")
        or ""
    ).lower()
    cwd = str(payload.get("cwd") or os.getcwd())

    if tool_name in (
        "write_file",
        "edit_file",
        "write_to_file",
        "replace_file_content",
        "multi_replace_file_content",
        "write",
        "edit",
    ):
        path, texts = _extract_write_texts(payload)
        hit = scan_secrets(texts, f"写入内容（{os.path.basename(path)}）", "secret.write_content", "secret")
        if hit:
            return hit
        if SENSITIVE_DIR_RE.search(path):
            return _apply_confirm_exempt(
                _ask(
                    "写入涉及敏感凭据目录（如 `.ssh`/`.aws`/`.gnupg`），须由用户明确授权（§3）。",
                    "credential.dir",
                    "credential",
                ),
                f"write {path}",
                cwd,
            )
        if ENV_FILE_RE.search(path):
            return _apply_confirm_exempt(
                _ask(
                    "写入环境变量文件可能落入凭据，请确认（§4）。",
                    "credential.env_write",
                    "credential",
                ),
                f"write {path}",
                cwd,
            )
        return None

    cmd = _extract_command(payload)
    auto_fix_rules = ("stdin.missing", "stdin.pipe_truncated")
    pending_audits: List[Tuple[Decision, str, str]] = []
    decision = evaluate_command(
        cmd, cwd=cwd, host=host, pending_audits=pending_audits
    )
    first_rule = decision.rule_id if decision is not None else ""
    # Pi 的 tool_call 可改写入参：把 `</dev/null` 的写法修正后直接回写，省掉一轮往返与再错一次。
    # 但 stdin 检查命中时后面的语句还没评估（`npm test && git push`），所以必须按修好的命令重算：
    # 只有在“除了修正重定向之外没有任何其它判定”时才自动生效，否则交回那份判定（force_ask 照旧弹确认）。
    for _ in range(PI_FIX_ROUNDS):
        if (
            host != "pi"
            or decision is None
            or decision.rule_id not in auto_fix_rules
            or not decision.fixed_command
        ):
            if decision is None:
                _flush_exempt_audits(pending_audits)
            return decision
        cmd = decision.fixed_command
        pending_audits = []
        decision = evaluate_command(cmd, cwd=cwd, host=host, pending_audits=pending_audits)
        if decision is None:
            _flush_exempt_audits(pending_audits)
            return Decision(
                "fix",
                "已自动修正 `</dev/null` 的 stdin 写法后执行。",
                first_rule,
                "stdin",
                cmd,
            )
    if decision is None:
        _flush_exempt_audits(pending_audits)
    return decision


def _emit(mode: str, decision: Optional[Decision]) -> int:
    if mode == "json":
        if decision is not None:
            payload = {
                "decision": decision.decision,
                "reason": decision.reason,
                "rule_id": decision.rule_id,
                "category": decision.category,
            }
            if decision.fixed_command:
                payload["fixed_command"] = decision.fixed_command
            print(json.dumps(payload, ensure_ascii=False))
        return 0

    if decision is not None:
        print(decision.reason or "命令被 Hook 策略拦截。", file=sys.stderr)
        return 2
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Shared non-interactive & safety command check")
    parser.add_argument("--mode", choices=("json", "exit2"), default="json")
    parser.add_argument("--host", choices=("antigravity", "pi", "generic"), default="antigravity")
    args = parser.parse_args()

    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            return _emit(args.mode, _deny("Hook 输入必须是 JSON 对象（fail-closed）。", "hook.invalid_payload", "hook"))
        return _emit(args.mode, evaluate_payload(payload, host=args.host))
    except Exception as exc:
        return _emit(args.mode, _deny(f"Hook 执行异常（fail-closed）：{exc}", "hook.error", "hook"))


if __name__ == "__main__":
    raise SystemExit(main())
