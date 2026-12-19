#!/usr/bin/env python3
"""Standalone pre-execution guardrail for DSH command/write payloads (Python 3.9+ compatible).

Enforces deterministic rules from AGENTS.md:
- Non-interactive stdin closure (`</dev/null`, on the pipeline head only) & blocking interactive
  command denial; commands that provably do not read stdin are exempt (a trailing path argument for
  `grep`/`rg`/`sed`/`awk`/`jq`, read-only `git` subcommands, `pytest`). A `</dev/null` on a later pipe
  stage that reads stdin severs the pipe there and is denied outright (`stdin.pipe_truncated`) — a
  misplaced redirect has exactly one fix, so it never asks the user. A top-level stdin hit carries
  the full repaired command in `reason` and `fixed_command` (the caller may rewrite the tool input
  and re-check it); recursive fragments never get a top-level rewrite.
- High-impact Git / destructive `rm -rf` confirmation (`force_ask`); recursive deletes are
  auto-allowed only for bounded rebuildable targets (temp dirs, cache/build outputs, empty dirs,
  clean `.gitignore`d trees, clean tracked files). A leading `~` is expanded against HOME before
  classifying unless the command reassigns HOME or runs as another user; extra user-owned delete
  prefixes live in `~/.config/agent-hooks/allow.json` (`rm_allow_prefixes`, see `_rm_allow_prefixes`)
- User-owned `confirm_exempt` list (`allow.json`, rule ids / `category` / `category.*` / `*`) turns
  matching `force_ask` rules into allow + one audit line in `~/.cache/agent-hooks/audit.jsonl`
  (see `_confirm_exempt`); the command is redacted for suspected secrets/high-entropy values and
  truncated to 300 chars. Missing/broken config never relaxes anything, `budget.ledger_extend`,
  `wrapper.env_split_unparsed`, `wrapper.recursion_limit`, `wrapper.dynamic_command` plus all
  `deny` rules are never exempted
- Secret / credential scanning on writes, commands, `.env` reads and `git commit` staged diffs (`deny` / `force_ask`)
- Publish / cloud destroy confirmation (`force_ask`)
- Hard timeout enforcement on network / probe commands (`deny`)
- Sensitive credential directory access confirmation (`force_ask`)
- Inline `python -c` / `node -e` literal pre-filter for `.env` and credential paths (`force_ask`)
- `ledger.py extend` (budget cap raise) confirmation (`force_ask`)

Boundary: this is a static command guard, not a bash interpreter. Interpreter-mediated
effects (`python3 -c "import shutil; ..."`, a freshly written script) cannot be
enumerated by regex; OS-level sandboxing is the backstop for those (see README).
The inline-script rule only matches literal `.env` / credential paths in the command's
arguments — string concatenation, base64, indirect imports and `-`/heredoc-fed scripts
stay outside the guard.
Known boundary: nested escaped backticks are not unescaped one level the way bash does
when the inner script is recursively evaluated; such commands stay outside this static guard.
The git-commit staged-diff secret scan runs before execution; a concurrent index/worktree change
between the hook and the commit is outside this pre-execution guard's guarantee.
Each decision carries a machine-readable `rule_id` and `category` for routing and
false-positive statistics.
"""

from __future__ import annotations

import argparse
from bisect import bisect_right
import json
import math
import os
import re
import shlex
import stat
import subprocess
import sys
import time
from typing import Iterable, List, NamedTuple, Optional, Tuple


class Decision(NamedTuple):
    decision: str
    reason: str
    rule_id: str
    category: str
    # 可直接执行的修复版命令；调用方可用它改写命令并复检，否则只写进 reason 供模型照抄。
    fixed_command: str = ""


def _deny(reason: str, rule_id: str, category: str) -> Decision:
    return Decision("deny", reason, rule_id, category)


def _ask(reason: str, rule_id: str, category: str) -> Decision:
    return Decision("force_ask", reason, rule_id, category)


class _EvalContext:
    """单次请求的评估预算与只读缓存（禁止跨请求的模块级缓存）。

    预算兜底把一次 hook 内的 git 子进程与纯扫描限制在 6s；allow.json 与
    rm_allow_prefixes 在该次请求内只读取/解析一次，每次评估新建实例。
    """

    def __init__(self, budget_seconds: float = 6.0):
        self.deadline = time.monotonic() + budget_seconds
        self.git_cache: dict = {}
        self.allow_config: Optional[dict] = None
        self.rm_allow_prefixes: Optional[Tuple[str, ...]] = None

    def remaining(self) -> float:
        return self.deadline - time.monotonic()

    def get_allow_config(self) -> dict:
        if self.allow_config is None:
            self.allow_config = _allow_config()
        return self.allow_config


SECRET_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("Private Key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP |ENCRYPTED )?PRIVATE KEY-----")),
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
            r"\b\s*[:=]\s*(?:[\"']([A-Za-z0-9+/=_-]{24,})[\"']|([A-Za-z0-9+/=_-]{24,}))"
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
    # 声明类内建不读 stdin（数组赋值内容由 `_array_assignment_remainder` 当数据去掉，不当命令）。
    "declare",
    "local",
    "readonly",
    "typeset",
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
    ":",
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
PREFIX_WRAPPERS = {
    "sudo",
    "doas",
    "env",
    "command",
    "exec",
    "nohup",
    "nice",
    "time",
    "xargs",
    "rtk",
    "stdbuf",
    "setsid",
}
XARGS_VALUE_FLAGS = ("-n", "-I", "-P", "-L", "-s", "-d", "-E", "-a")
# `-n` 是 sudo 的布尔开关（非交互），不在带值集合里；`nice -n` 才带值。
SUDO_VALUE_FLAGS = ("-u", "-g", "-h", "-p", "-r", "-t", "-C", "-D", "-R", "-T", "-U")
DOAS_VALUE_FLAGS = ("-u", "-C", "-a")
STDBUF_VALUE_FLAGS = ("-i", "-o", "-e", "--input", "--output", "--error")
ENV_VALUE_FLAGS = ("-u", "-C", "-S", "--unset", "--chdir")


def _short_option_consumes_next(token: str, value_flags: Tuple[str, ...]) -> bool:
    """Whether a short option token (including clusters like `-nu`) takes the next argv item."""
    if not token.startswith("-") or token.startswith("--"):
        return False
    flags = token[1:]
    for pos, ch in enumerate(flags):
        if ("-" + ch) in value_flags:
            return pos == len(flags) - 1
    return False


def _env_split_string_value(tokens: List[str], index: int) -> Optional[Tuple[str, int]]:
    """Return `(value, next_index)` when tokens[index] is env's `-S`/`--split-string`."""
    token = tokens[index]
    if token == "--split-string":
        if index + 1 < len(tokens):
            return tokens[index + 1], index + 2
        return "", index + 1
    if token.startswith("--split-string="):
        return token.split("=", 1)[1], index + 1
    if not token.startswith("-") or token.startswith("--"):
        return None
    flags = token[1:]
    for pos, ch in enumerate(flags):
        if ch == "S":
            attached = flags[pos + 1 :]
            if attached:
                return attached, index + 1
            if index + 1 < len(tokens):
                return tokens[index + 1], index + 2
            return "", index + 1
        if ("-" + ch) in ENV_VALUE_FLAGS:
            return None
    return None


def _split_env_string(value: str, env_values: dict) -> Optional[List[str]]:
    """Static GNU env `-S` tokenization; return None when expansion/quoting is uncertain."""
    out: List[str] = []
    current: List[str] = []
    in_token = False
    quote: Optional[str] = None
    i = 0
    n = len(value)
    simple = {
        "a": "\a",
        "b": "\b",
        "e": "\x1b",
        "f": "\f",
        "n": "\n",
        "r": "\r",
        "t": "\t",
        "v": "\v",
        "\\": "\\",
        "_": " ",
    }
    while i < n:
        ch = value[i]
        if quote is None and ch.isspace():
            if in_token:
                out.append("".join(current))
                current = []
                in_token = False
            i += 1
            continue
        if quote is None and not in_token and ch == "#":
            break
        in_token = True
        if ch == "\\":
            if i + 1 >= n:
                return None
            nxt = value[i + 1]
            if nxt == "c":
                if current:
                    out.append("".join(current))
                in_token = False
                current = []
                break
            if nxt == "x" and i + 3 < n:
                digits = value[i + 2 : i + 4]
                if re.fullmatch(r"[0-9A-Fa-f]{2}", digits):
                    current.append(chr(int(digits, 16)))
                    i += 4
                    continue
            if nxt in "01234567":
                end = i + 1
                while end < n and end < i + 4 and value[end] in "01234567":
                    end += 1
                current.append(chr(int(value[i + 1 : end], 8)))
                i = end
                continue
            if nxt in "uU":
                width = 4 if nxt == "u" else 8
                digits = value[i + 2 : i + 2 + width]
                if len(digits) == width and re.fullmatch(r"[0-9A-Fa-f]+", digits):
                    try:
                        current.append(chr(int(digits, 16)))
                    except ValueError:
                        return None
                    i += 2 + width
                    continue
            if nxt in simple:
                current.append(simple[nxt])
            else:
                current.append(nxt)
            i += 2
            continue
        if ch in "'\"":
            if quote == ch:
                quote = None
                i += 1
                continue
            if quote is None:
                quote = ch
                i += 1
                continue
            current.append(ch)
            i += 1
            continue
        if value.startswith("${", i):
            close = value.find("}", i + 2)
            if close < 0:
                return None
            name = value[i + 2 : close]
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                return None
            if name not in env_values:
                return None
            current.append(env_values[name])
            i = close + 1
            continue
        if ch == "$":
            return None
        current.append(ch)
        i += 1
    if quote is not None:
        return None
    if in_token:
        out.append("".join(current))
    return out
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
    r"(?<![\w.-])(?:"
    r"(?:~[^/\s\"']*|\$\{?HOME\}?|/Users/[^/\s\"']+|/home/[^/\s\"']+)/"
    r"\."
    r"(?:ssh|aws|gnupg|netrc|docker|kube|git-credentials|npmrc|pypirc|config/(?:gh|gcloud))"
    r"(?:/|\b|\s|$)"
    r"|(?:\.{1,2}/)*\."
    r"(?:ssh|aws|gnupg|netrc|docker|kube|git-credentials|npmrc|pypirc|config/(?:gh|gcloud))"
    r"/)",
    re.IGNORECASE,
)
CREDENTIAL_DIR_NAMES = {
    ".ssh",
    ".aws",
    ".gnupg",
    ".netrc",
    ".docker",
    ".kube",
    ".git-credentials",
    ".npmrc",
    ".pypirc",
}
CREDENTIAL_DIR_LITERAL_RE = re.compile(
    r"""(['"])(?:[^'"\n]*/)?\.(?:ssh|aws|gnupg|netrc|docker|kube|git-credentials|npmrc|pypirc|config/(?:gh|gcloud))\1""",
    re.IGNORECASE,
)
# 凭据路径复查的系统调用上界：超限即 fail-closed（返回 True，触发 credential.dir 确认）。
MAX_CRED_REALPATH_PROBES = 64
MAX_CRED_LSTAT_PROBES = 256
# 能内嵌脚本的 shell：`-c` 串、`--command`（fish/su）里的命令递归评估。
SHELL_C_CMDS = ("sh", "bash", "zsh", "dash", "ash", "ksh", "fish")
MAX_EVAL_DEPTH = 12
MAX_STDIN_BYTES = 10 * 1024 * 1024
# timeout/gtimeout 的时长 token：有限数值（可带单位）与非有限值分开解析。
_TIMEOUT_DURATION_RE = re.compile(
    r"^(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?[smhdSMHD]?$"
)
_NONFINITE_TIMEOUT_RE = re.compile(r"^[+-]?(?:inf(?:inity)?|nan)[smhd]?$", re.IGNORECASE)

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
# 预算扩口/无法静态确认的包装器：设计上的“必须用户确认”，任何豁免写法（包括 `*`）都不能绕过。
EXEMPT_PROTECTED_RULES = (
    "budget.ledger_extend",
    "wrapper.env_split_unparsed",
    "wrapper.recursion_limit",
    "wrapper.dynamic_command",
)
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
# 各 git 子命令的长选项全集：用于判定“合法长选项缩写”（唯一前缀），避免把歧义前缀当命中。
GIT_SWITCH_LONG_OPTIONS = (
    "create",
    "force-create",
    "guess",
    "discard-changes",
    "quiet",
    "recurse-submodules",
    "progress",
    "merge",
    "conflict",
    "detach",
    "track",
    "force",
    "orphan",
    "overwrite-ignore",
    "ignore-other-worktrees",
)
GIT_SWITCH_VALUE_LONG_OPTIONS = ("create", "force-create", "conflict", "orphan")
GIT_CHECKOUT_LONG_OPTIONS = (
    "guess",
    "overlay",
    "auto-advance",
    "quiet",
    "recurse-submodules",
    "progress",
    "merge",
    "conflict",
    "detach",
    "track",
    "force",
    "orphan",
    "overwrite-ignore",
    "ignore-other-worktrees",
    "ours",
    "theirs",
    "patch",
    "unified",
    "inter-hunk-context",
    "ignore-skip-worktree-bits",
    "pathspec-from-file",
    "pathspec-file-nul",
)
GIT_CHECKOUT_VALUE_LONG_OPTIONS = (
    "conflict",
    "orphan",
    "unified",
    "inter-hunk-context",
    "pathspec-from-file",
)
GIT_CHECKOUT_PATH_OPTIONS = (
    "ours",
    "theirs",
    "patch",
    "ignore-skip-worktree-bits",
    "pathspec-from-file",
    "pathspec-file-nul",
)
GIT_RESTORE_LONG_OPTIONS = (
    "source",
    "staged",
    "worktree",
    "ignore-unmerged",
    "overlay",
    "quiet",
    "recurse-submodules",
    "progress",
    "merge",
    "conflict",
    "ours",
    "theirs",
    "patch",
    "unified",
    "inter-hunk-context",
    "ignore-skip-worktree-bits",
    "pathspec-from-file",
    "pathspec-file-nul",
)
GIT_RESTORE_VALUE_LONG_OPTIONS = (
    "source",
    "conflict",
    "unified",
    "inter-hunk-context",
    "pathspec-from-file",
)
GIT_CLEAN_LONG_OPTIONS = ("quiet", "dry-run", "force", "interactive", "exclude")
GIT_CLEAN_VALUE_LONG_OPTIONS = ("exclude",)
GIT_RESET_LONG_OPTIONS = (
    "quiet",
    "no-refresh",
    "refresh",
    "mixed",
    "soft",
    "hard",
    "merge",
    "keep",
    "recurse-submodules",
    "patch",
    "auto-advance",
    "unified",
    "inter-hunk-context",
    "intent-to-add",
    "pathspec-from-file",
    "pathspec-file-nul",
)
GIT_RESET_VALUE_LONG_OPTIONS = ("unified", "inter-hunk-context", "pathspec-from-file")
GIT_UPDATE_REF_LONG_OPTIONS = (
    "delete",
    "no-deref",
    "deref",
    "stdin",
    "create-reflog",
    "batch-updates",
)
GIT_WORKTREE_REMOVE_LONG_OPTIONS = ("force", "no-force")
GIT_BRANCH_LONG_OPTIONS = (
    "all",
    "remotes",
    "delete",
    "list",
    "move",
    "copy",
    "force",
    "set-upstream-to",
    "unset-upstream",
    "show-current",
    "verbose",
    "quiet",
    "track",
    "no-track",
    "create-reflog",
    "edit-description",
    "contains",
    "no-contains",
    "merged",
    "no-merged",
    "points-at",
    "format",
    "sort",
    "column",
    "color",
    "abbrev",
    "recurse-submodules",
    "ignore-case",
)
GIT_BRANCH_VALUE_LONG_OPTIONS = (
    "set-upstream-to",
    "contains",
    "no-contains",
    "merged",
    "no-merged",
    "points-at",
    "format",
    "sort",
)

# 允许紧贴命令词的无空格写法（`ls</dev/null`），但仍排除 `>&` / `&>` 这类输出重定向。
STDIN_REDIRECTION_RE = re.compile(r"0?<(?:&-|\s*[^\s<(&>])|0?<>|<<<?")


def _scan_ansi_c_quote_end(text: str, start: int) -> int:
    """从 `$'` 之后位置 `start` 扫描到配对未转义 `'` 之后；未闭合时返回 `len(text)`。"""
    n = len(text)
    j = start
    while j < n:
        if text[j] == "\\":
            j = min(j + 2, n)
            continue
        if text[j] == "'":
            return j + 1
        j += 1
    return n


def _scan_backtick_end(text: str, start: int) -> Tuple[int, bool]:
    """从起始反引号之后位置 `start` 扫描到未转义配对反引号之后，返回 `(end, closed)`。"""
    n = len(text)
    j = start
    while j < n:
        if text[j] == "\\":
            j = min(j + 2, n)
            continue
        if text[j] == "`":
            return j + 1, True
        j += 1
    return n, False


def _is_comment_start(text: str, index: int) -> bool:
    """Shell 注释起点：词首/空白或 shell 操作符之后的 `#`。"""
    if index < 0 or index >= len(text) or text[index] != "#":
        return False
    if index == 0:
        return True
    prev = text[index - 1]
    return prev.isspace() or prev in ";|&()<>"


def _backslash_newline_len(text: str, index: int) -> int:
    """反斜杠续行的字符数（2 或 3）；不是续行返回 0。"""
    if text.startswith("\\\n", index):
        return 2
    if text.startswith("\\\r\n", index):
        return 3
    return 0


def _scan_balanced(
    text: str, start: int, opener: str = "(", closer: str = ")"
) -> Tuple[int, bool]:
    """从 `opener` 之后位置 `start` 扫描到配对 `closer` 之后，返回 `(end, closed)`。

    正确处理：反斜杠转义、`$'...'` ANSI-C 引号、`'...'` 单引号、`"..."` 双引号
    （含其内嵌套 `$(...)` 与反引号）、反引号、引号外 `#` 注释（至换行）、以及嵌套 `opener`/`closer`。
    当 `opener != "("` 时，也会完整跳过内部的 `$(...)`/`<(...)`/`>(...)` 与普通 `(...)` 子句，
    避免其中字符误配 `closer`。
    """
    n = len(text)
    j = start
    depth = 1
    at_word_start = True
    while j < n and depth > 0:
        ch = text[j]
        if ch == "\\":
            cont = _backslash_newline_len(text, j)
            if cont:
                j += cont
                continue
            j = min(j + 2, n)
            at_word_start = False
            continue
        if text.startswith("$'", j):
            j = _scan_ansi_c_quote_end(text, j + 2)
            at_word_start = False
            continue
        if ch == "'":
            k = text.find("'", j + 1)
            j = n if k == -1 else k + 1
            at_word_start = False
            continue
        if ch == '"':
            j += 1
            while j < n and text[j] != '"':
                if text[j] == "\\":
                    j = min(j + 2, n)
                    continue
                if text.startswith("$(", j):
                    j, _ = _scan_balanced(text, j + 2, "(", ")")
                    continue
                if text[j] == "`":
                    j, _ = _scan_backtick_end(text, j + 1)
                    continue
                j += 1
            j = min(j + 1, n)
            at_word_start = False
            continue
        if ch == "`":
            j, _ = _scan_backtick_end(text, j + 1)
            at_word_start = False
            continue
        if (
            text.startswith("$(", j)
            or text.startswith("${", j)
            or (ch in "<>" and text.startswith("(", j + 1))
        ):
            if text.startswith("${", j):
                j, _ = _scan_balanced(text, j + 2, "{", "}")
            else:
                j, _ = _scan_balanced(text, j + 2, "(", ")")
            at_word_start = False
            continue
        if opener == "(" and at_word_start and ch == "#":
            nl = text.find("\n", j)
            j = n if nl == -1 else nl + 1
            at_word_start = True
            continue
        if opener != "(" and ch == "(":
            j, _ = _scan_balanced(text, j + 1, "(", ")")
            at_word_start = False
            continue
        if ch == opener:
            depth += 1
        elif ch == closer:
            depth -= 1
        at_word_start = ch.isspace() or ch in ";|&()<>"
        j += 1
    return j, depth == 0


def _heredoc_starts(line: str) -> List[Tuple[str, bool]]:
    """引号感知扫描一行的 heredoc 起点，返回 [(定界符, 定界符是否带引号)]。

    单/双引号内的 `<<` 与引号外的 `#` 注释不是 heredoc 起点，因此 `echo "<<EOF"`
    不会吞掉后续行；`<<<`（herestring）也不算。
    """
    found: List[Tuple[str, bool]] = []
    i = 0
    n = len(line)
    at_word_start = True
    while i < n:
        ch = line[i]
        if ch == "\\":
            cont = _backslash_newline_len(line, i)
            if cont:
                i += cont
                continue
            i += 2
            at_word_start = False
            continue
        if line.startswith("$'", i):
            i = _scan_ansi_c_quote_end(line, i + 2)
            at_word_start = False
            continue
        if ch == "'":
            j = line.find("'", i + 1)
            i = n if j == -1 else j + 1
            at_word_start = False
            continue
        if ch == '"':
            i += 1
            while i < n and line[i] != '"':
                i += 2 if line[i] == "\\" else 1
            i += 1
            at_word_start = False
            continue
        if (
            line.startswith("$(", i)
            or line.startswith("${", i)
            or (ch in "<>" and line.startswith("(", i + 1))
        ):
            if line.startswith("${", i):
                i, _ = _scan_balanced(line, i + 2, "{", "}")
            else:
                i, _ = _scan_balanced(line, i + 2, "(", ")")
            at_word_start = False
            continue
        if ch == "`":
            i, closed = _scan_backtick_end(line, i + 1)
            if not closed:
                i += 1
            at_word_start = False
            continue
        if at_word_start and ch == "#":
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
                at_word_start = False
                continue
            m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", line[j:])
            if m:
                found.append((m.group(0), False))
                i = j + len(m.group(0))
                at_word_start = False
                continue
        at_word_start = ch.isspace() or ch in ";|&()<>"
        i += 1
    return found


def _strip_heredoc_bodies(cmd: str) -> Tuple[str, List[str], List[int]]:
    """移除 heredoc 正文，返回 (清理后的命令, 未加引号 heredoc 的正文, 保留行在原文的起点)。

    正文本身不是命令，全部不留在返回的命令里；未加引号定界符的正文仍会做
    `$(...)` / 反引号替换，由调用方按隐藏命令评估，带引号定界符的正文直接丢弃。
    """
    lines = cmd.splitlines()
    if len(lines) <= 1:
        return cmd, [], [0] if cmd else []
    out: List[str] = []
    line_starts: List[int] = []
    pending: List[Tuple[str, bool]] = []
    bodies: List[str] = []
    body: List[str] = []
    offset = 0
    for raw in cmd.splitlines(keepends=True):
        line = raw.splitlines()[0] if raw.splitlines() else ""
        line_start = offset
        offset += len(raw)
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
        line_starts.append(line_start)
        pending.extend(_heredoc_starts(line))
    # 未写结束定界符时 bash 仍把余下各行当正文执行其中的替换，不能整段丢弃。
    if pending and not pending[0][1] and body:
        bodies.append("\n".join(body))
    return "\n".join(out), bodies, line_starts


def _strip_comments(text: str) -> str:
    """只剔除引号外的 `#` 注释；引号内容原样保留（替换仍在其中）。"""
    result: List[str] = []
    i = 0
    n = len(text)
    in_sq = False
    in_dq = False
    at_word_start = True
    while i < n:
        ch = text[i]
        if in_sq:
            result.append(ch)
            if ch == "'":
                in_sq = False
            i += 1
            continue
        if in_dq:
            if ch == "\\" and i + 1 < n:
                result.append(text[i : i + 2])
                i += 2
                continue
            if text.startswith("$(", i):
                end, _ = _scan_balanced(text, i + 2, "(", ")")
                result.append(text[i:end])
                i = end
                continue
            if ch == '"':
                in_dq = False
            result.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            cont = _backslash_newline_len(text, i)
            if cont:
                result.append(text[i : i + cont])
                i += cont
                continue
            result.append(text[i : i + 2])
            at_word_start = False
            i += 2
            continue
        if text.startswith("$'", i):
            end = _scan_ansi_c_quote_end(text, i + 2)
            result.append(text[i:end])
            at_word_start = False
            i = end
            continue
        if ch == "'":
            in_sq = True
            at_word_start = False
        elif ch == '"':
            in_dq = True
            at_word_start = False
        elif text.startswith("$(", i) or (ch in "<>" and text.startswith("(", i + 1)):
            end, closed = _scan_balanced(text, i + 2, "(", ")")
            if closed:
                result.append(text[i:end])
                at_word_start = False
                i = end
                continue
        elif text.startswith("${", i):
            end, closed = _scan_balanced(text, i + 2, "{", "}")
            if closed:
                result.append(text[i:end])
                at_word_start = False
                i = end
                continue
        elif ch == "`":
            end, closed = _scan_backtick_end(text, i + 1)
            if closed:
                result.append(text[i:end])
                at_word_start = False
                i = end
                continue
        elif at_word_start and ch == "#":
            while i < n and text[i] != "\n":
                i += 1
            continue
        result.append(ch)
        at_word_start = ch.isspace() or ch in ";|&()<>"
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
            if text.startswith("$(", i):
                end, _ = _scan_balanced(text, i + 2, "(", ")")
                out.append(text[i:end])
                i = end
                continue
            if ch == '"':
                in_dq = False
            out.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            out.append(text[i : i + 2])
            i += 2
            continue
        if text.startswith("$'", i):
            i = _scan_ansi_c_quote_end(text, i + 2)
            out.append(" ")
            continue
        if text.startswith("$(", i) or (ch in "<>" and text.startswith("(", i + 1)):
            end, _ = _scan_balanced(text, i + 2, "(", ")")
            out.append(text[i:end])
            i = end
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
    """Replace quoted literals with `Q` so redirections inside them are not counted.

    Single pass: `$'...'`, `'...'` and `"..."` spans become `Q`; inside double quotes
    `$(...)` and closed backtick spans are skipped whole, so quotes nested in a
    substitution cannot end the outer double quote early. Text outside quotes is kept.
    """
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            out.append(text[i : i + 2])
            i += 2
            continue
        if text.startswith("$'", i):
            i = _scan_ansi_c_quote_end(text, i + 2)
            out.append("Q")
            continue
        if ch == "'":
            k = text.find("'", i + 1)
            i = n if k == -1 else k + 1
            out.append("Q")
            continue
        if ch == '"':
            j = i + 1
            while j < n and text[j] != '"':
                if text[j] == "\\":
                    j = min(j + 2, n)
                    continue
                if text.startswith("$(", j):
                    j, _ = _scan_balanced(text, j + 2, "(", ")")
                    continue
                if text[j] == "`":
                    end_bt, closed_bt = _scan_backtick_end(text, j + 1)
                    if closed_bt:
                        j = end_bt
                        continue
                j += 1
            i = min(j + 1, n)
            out.append("Q")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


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
        if text[i] == "\\" and i + 1 < n:
            out.append(text[i : i + 2])
            i += 2
            continue
        if text.startswith("$'", i):
            end = _scan_ansi_c_quote_end(text, i + 2)
            out.append(text[i:end])
            i = end
            continue
        if text[i] == "'":
            k = text.find("'", i + 1)
            end = n if k == -1 else k + 1
            out.append(text[i:end])
            i = end
            continue
        if text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                if text[j] == "\\":
                    j = min(j + 2, n)
                    continue
                if text.startswith("$(", j):
                    j, _ = _scan_balanced(text, j + 2, "(", ")")
                    continue
                if text[j] == "`":
                    end_bt, closed_bt = _scan_backtick_end(text, j + 1)
                    if closed_bt:
                        j = end_bt
                        continue
                j += 1
            end = min(j + 1, n)
            out.append(text[i:end])
            i = end
            continue
        if text.startswith("$(", i):
            end, _ = _scan_balanced(text, i + 2, "(", ")")
            out.append(placeholder)
            i = end
            continue
        if text[i] == "`":
            end, closed = _scan_backtick_end(text, i + 1)
            if closed:
                out.append(placeholder)
                i = end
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
        if text[i] == "\\":
            i = min(i + 2, n)
            continue
        if text.startswith("$(", i):
            end, closed = _scan_balanced(text, i + 2, "(", ")")
            inner = text[i + 2 : end - 1] if closed else text[i + 2 : end]
            if inner.strip():
                found.append(inner)
            i = end
            continue
        if text[i] == "`":
            end, closed = _scan_backtick_end(text, i + 1)
            if not closed:
                break
            inner = text[i + 1 : end - 1]
            if inner.strip():
                found.append(inner)
            i = end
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
                i = min(i + 2, n)
                continue
            if text.startswith("$(", i):
                i, _ = _scan_balanced(text, i + 2, "(", ")")
                continue
            if ch == '"':
                in_dq = False
            i += 1
            continue
        if ch == "\\":
            i = min(i + 2, n)
            continue
        if text.startswith("$'", i):
            i = _scan_ansi_c_quote_end(text, i + 2)
            continue
        if text.startswith("$(", i):
            i, _ = _scan_balanced(text, i + 2, "(", ")")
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
            end, closed = _scan_balanced(text, i + 2, "(", ")")
            inner = text[i + 2 : end - 1] if closed else text[i + 2 : end]
            if inner.strip():
                found.append(inner)
            i = end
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


def _pipe_redirect_label(seg: str, tokens: Optional[List[str]] = None) -> str:
    """返回这段会因 `</dev/null` 截断管道的 stdin 过滤命令名；没有则返回空串。

    检测前先剥注释：`grep fix # </dev/null` 的 `#` 之后是注释，不是重定向。
    归属命令由 `_unwrap_prefixes` 解析（`/usr/bin/xargs`、`sudo -u x grep`、`env LANG=C xargs`
    都能落到真实命令）；只有 `xargs` 例外——它是 `PREFIX_WRAPPERS`，剥前缀后看不见，但它自己读 stdin。
    扫全部 token 会把参数里的同名文件（`npm run sort`、`node x.js file`）也算成归属命令。
    `tokens` 可传入调用方已算好的分词结果（仍会复制后再解包，避免被就地改写）。
    """
    cleaned = _strip_comments(seg)
    if not STDIN_DEVNULL_RE.search(_mask_substitutions(_mask_quotes(cleaned))):
        return ""
    if tokens is None:
        tokens = _tokenize(cleaned)
    seg_base, _, _, _, env_unparsed = _unwrap_prefixes(list(tokens))
    if env_unparsed:
        return "env -S"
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


# 控制关键字/取反/`time` 前缀（`time -p` 可选）；其后紧跟的 `(...)` 是命令位置上的子 shell 组。
GROUP_PREFIX_RE = re.compile(
    r"(?:(?:if|then|elif|else|while|until|do|!)\s+|time(?:\s+-p)?\s+)"
)
# 仅由控制前缀 token 组成的整段（token 之间必须有空白，避免 `ifwhile` 这类命令名被拆成两个关键字）。
CONTROL_PREFIX_TOKEN = r"(?:if|then|elif|else|while|until|do|!|time(?:\s+-p)?)"
CONTROL_PREFIX_ONLY_RE = re.compile(
    rf"{CONTROL_PREFIX_TOKEN}(?:\s+{CONTROL_PREFIX_TOKEN})*"
)
# 数组赋值尾巴：最后空白分隔的 token 必须是合法赋值名（`arr=`/`arr+=`，允许 `declare -a arr=`）。
ARRAY_ASSIGN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")


def _pipeline_stage(buf: List[str]) -> str:
    """buf 中最后一个 `|` 之后的文本（语句按 `;` 切分时 `|` 仍是 pipeline stage 边界）。"""
    raw = "".join(buf)
    return raw[raw.rfind("|") + 1 :]


def _strip_group_prefixes(text: str) -> str:
    """剥掉行首一个或多个控制前缀 token（`if`/`then`/…/`!`/`time [-p]`），返回剩余文本。"""
    rest = text.lstrip()
    while rest:
        match = GROUP_PREFIX_RE.match(rest)
        if match is None:
            break
        rest = rest[match.end() :].lstrip()
    return rest


def _case_suffix_is_prefixes(rest: str) -> bool:
    """最后一个引号外 `)` 之后的文本是否只由控制前缀 token 组成（空后缀也算）。

    覆盖 `case x in x) (...)` 以及 `case x in x) ! (...)` / `case x in x) time -p (...)`。
    引号、替换（`$(...)` / 反引号）与反斜杠转义内的 `)` 都不算 case 标签边界。
    """
    if any(ch in rest for ch in "'\"\\`$"):
        masked = _mask_substitutions(_mask_quotes(rest))
        # `\)` 是字面量右括号；把它和反斜杠一起抹掉，避免被 rfind 当成 case 标签。
        masked = re.sub(r"\\.", "  ", masked)
    else:
        # 没有引号/转义/替换语法时两个掩码都原样返回：跳过逐字符 Python 循环，
        # 避免 `_group_position` 在长前缀（如大量 `()` 对）上每次 O(n) 重扫成 O(n²)。
        masked = rest
    pos = masked.rfind(")")
    if pos < 0:
        return False
    suffix = masked[pos + 1 :]
    return not suffix.strip() or _strip_group_prefixes(suffix) == ""


_CASE_HEADER_RE = re.compile(r"case(?=\s|$)")


def _case_in_end(text: str, start: int) -> Optional[int]:
    """`case <词> in` 的 `in` 关键字结束位置；支持 `in(` 这种无空格粘连。"""
    if not text.startswith("in", start):
        return None
    end = start + 2
    if end < len(text) and not (text[end].isspace() or text[end] == "("):
        return None
    return end


def _skip_bracket_expr(text: str, start: int) -> int:
    """跳过从 `start` 开始的 shell 方括号表达式，返回 `]` 之后；未闭合退回 start+1。"""
    n = len(text)
    i = start + 1
    if i < n and text[i] in "!^":
        i += 1
    if i < n and text[i] == "]":
        i += 1
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "]":
            return i + 1
        i += 1
    return start + 1


def _skip_shell_word(text: str, start: int) -> int:
    """扫描一个 shell 词到引号/转义/替换之外的首个空白，返回词尾位置。"""
    n = len(text)
    i = start
    while i < n and not text[i].isspace():
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if text.startswith("$'", i):
            i = _scan_ansi_c_quote_end(text, i + 2)
            continue
        if ch == "'":
            k = text.find("'", i + 1)
            i = n if k == -1 else k + 1
            continue
        if ch == '"':
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\":
                    i = min(i + 2, n)
                    continue
                if text.startswith("$(", i):
                    i, _ = _scan_balanced(text, i + 2, "(", ")")
                    continue
                if text.startswith("${", i):
                    i, _ = _scan_balanced(text, i + 2, "{", "}")
                    continue
                if text[i] == "`":
                    end_bt, closed = _scan_backtick_end(text, i + 1)
                    i = end_bt if closed else i + 1
                    continue
                i += 1
            i = min(i + 1, n)
            continue
        if text.startswith("$(", i):
            i, _ = _scan_balanced(text, i + 2, "(", ")")
            continue
        if text.startswith("${", i):
            i, _ = _scan_balanced(text, i + 2, "{", "}")
            continue
        if ch in "<>" and text.startswith("(", i + 1):
            i, _ = _scan_balanced(text, i + 2, "(", ")")
            continue
        if ch == "`":
            end_bt, closed = _scan_backtick_end(text, i + 1)
            if closed:
                i = end_bt
                continue
        if ch == "[":
            end = _skip_bracket_expr(text, i)
            if end > i + 1:
                i = end
                continue
        if ch == "(":
            end, closed = _scan_balanced(text, i + 1, "(", ")")
            if closed:
                i = end
                continue
        i += 1
    return i


def _case_label_end(text: str, *, leading_paren: bool = False) -> Optional[int]:
    """返回 case 模式标签顶层闭合 `)` 之后的位置；跳过引号/转义/替换/extglob 内括号。"""
    n = len(text)
    i = 0
    depth = 0
    if leading_paren:
        while i < n and text[i].isspace():
            i += 1
        if i < n and text[i] == "(":
            i += 1
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if text.startswith("$'", i):
            i = _scan_ansi_c_quote_end(text, i + 2)
            continue
        if ch == "'":
            k = text.find("'", i + 1)
            i = n if k == -1 else k + 1
            continue
        if ch == '"':
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\":
                    i = min(i + 2, n)
                    continue
                if text.startswith("$(", i):
                    i, _ = _scan_balanced(text, i + 2, "(", ")")
                    continue
                if text.startswith("${", i):
                    i, _ = _scan_balanced(text, i + 2, "{", "}")
                    continue
                if text[i] == "`":
                    end_bt, closed = _scan_backtick_end(text, i + 1)
                    i = end_bt if closed else i + 1
                    continue
                i += 1
            i = min(i + 1, n)
            continue
        if text.startswith("$(", i):
            i, _ = _scan_balanced(text, i + 2, "(", ")")
            continue
        if text.startswith("${", i):
            i, _ = _scan_balanced(text, i + 2, "{", "}")
            continue
        if ch in "<>" and text.startswith("(", i + 1):
            i, _ = _scan_balanced(text, i + 2, "(", ")")
            continue
        if ch == "`":
            end_bt, closed = _scan_backtick_end(text, i + 1)
            if closed:
                i = end_bt
                continue
        if ch == "[":
            end = _skip_bracket_expr(text, i)
            if end > i + 1:
                i = end
                continue
        if ch == "(":
            depth += 1
            i += 1
            continue
        if ch == ")":
            if depth > 0:
                depth -= 1
                i += 1
                continue
            return i + 1
        i += 1
    return None


def _strip_case_label_prefix(
    text: str, *, leading_paren: bool = False
) -> Optional[Tuple[str, str]]:
    """按 case 语法从语句首部剥掉 case 头或分支标签，返回 (去掉的部分, 余下部分)。"""
    stripped = text.lstrip()
    lead = len(text) - len(stripped)
    if _CASE_HEADER_RE.match(stripped):
        i = len("case")
        while i < len(stripped) and stripped[i].isspace():
            i += 1
        i = _skip_shell_word(stripped, i)
        while i < len(stripped) and stripped[i].isspace():
            i += 1
        in_end = _case_in_end(stripped, i)
        if in_end is None:
            return None
        i = in_end
        end = _case_label_end(stripped[i:], leading_paren=True)
        if end is None:
            return None
        cut = lead + i + end
        return text[:cut], text[cut:]
    end = _case_label_end(text, leading_paren=leading_paren)
    if end is None:
        return None
    return text[:end], text[end:]


def _group_position(buf: List[str], allow_array: bool = True) -> bool:
    """`(` 是否位于可识别的命令分组位置（只检查当前 pipeline stage：最后一个 `|` 之后）。

    是的位置：stage 开头、控制前缀 token 序列之后、数组赋值 `name=(`/`name+=(` 的最后一个
    空白分隔 token（`declare -a arr=(` 亦可，仅 allow_array 时）或 case 模式标签 `pattern)`
    （其后可再跟 `!`/`time [-p]` 等控制前缀）之后（引号内不算）。其它上下文不整组跳过，
    让组内分隔符照常切分检查。
    """
    raw = _pipeline_stage(buf)
    stripped = raw.strip()
    if not stripped:
        return True
    # `(` 之前只剩控制前缀（`time -p` 的 `-p` 与 `time` 之间可以是任意空白）时是命令位置。
    if CONTROL_PREFIX_ONLY_RE.fullmatch(stripped):
        return True
    # 没有 `)` 时 case 标签后缀分支必为 False（掩码只会移除字符，不会产生 `)`）；
    # 跳过整段掩码/正则扫描，避免长前缀串上每个 `(` 都做一次全量 O(n) 扫描。
    if ")" in raw:
        rest = _strip_group_prefixes(raw)
        if _case_suffix_is_prefixes(rest):
            return True
    if allow_array and ARRAY_ASSIGN_RE.fullmatch(stripped.rsplit(None, 1)[-1]):
        return True
    return False


COMPOUND_OPEN_RE = re.compile(r"^(?:if|while|until|for|select|case)(?=$|[\s(;&|])")
COMPOUND_CLOSE_RE = re.compile(r"^(?:fi|done|esac)(?=$|[\s;&|])")
COMPOUND_NEUTRAL_WORDS = {"then", "else", "do", "!", "time", "-p"}


def _leading_compound_keywords(text: str, *, branch_label: bool = False) -> List[str]:
    """语句开头连续的控制关键字（`if`/`while`/`then`/`do`/`fi`…），遇到第一个普通命令词即停。

    `case <词> in <模式>)` 之后仍是命令位置：`a) while read …` 的 `while` 要计入，否则内层
    `done`/`fi` 会被错配给外层 `case`，`esac < file` 的重定向也传不到内层条件位。
    """
    raw = _strip_comments(text)
    if branch_label and not _CASE_HEADER_RE.match(raw.lstrip()):
        split = _strip_case_label_prefix(raw, leading_paren=True)
        if split is not None:
            raw = split[1]
    masked = _mask_substitutions(_mask_quotes(raw)).strip()
    n = len(masked)
    keywords: List[str] = []
    index = 0
    while index < n:
        while index < n and masked[index].isspace():
            index += 1
        if index >= n:
            break
        candidate = masked[index:]
        # 只有开头可能是控制关键字/中性词时才需要算出整个词的边界；否则下一句必然 break，
        # 不必在长括号串这类非关键字词上调用昂贵的逐字符 `_skip_shell_word`。
        if not (
            COMPOUND_OPEN_RE.match(candidate)
            or COMPOUND_CLOSE_RE.match(candidate)
            or any(candidate.startswith(word) for word in COMPOUND_NEUTRAL_WORDS)
        ):
            break
        word_end = _skip_shell_word(masked, index)
        word = masked[index:word_end]
        index = word_end
        if COMPOUND_OPEN_RE.match(word) or COMPOUND_CLOSE_RE.match(word):
            keywords.append(word)
            if COMPOUND_OPEN_RE.match(word) and word.startswith("case"):
                while index < n and masked[index].isspace():
                    index += 1
                index = _skip_shell_word(masked, index)
                while index < n and masked[index].isspace():
                    index += 1
                in_end = _case_in_end(masked, index)
                if in_end is None:
                    break
                index = in_end
                end = _case_label_end(masked[index:], leading_paren=True)
                if end is None:
                    break
                index += end
            continue
        if word in COMPOUND_NEUTRAL_WORDS:
            continue
        break
    return keywords


def _statement_compound_delta(stmt: str, *, branch_label: bool = False) -> Tuple[int, int]:
    """语句开头的控制关键字带来的（开启数, 收尾数）。"""
    openers = closers = 0
    for word in _leading_compound_keywords(stmt, branch_label=branch_label):
        if COMPOUND_OPEN_RE.match(word):
            openers += 1
        else:
            closers += 1
    return openers, closers


def _compound_structure(statements: List[str]):
    """按语句配对复合命令。

    返回 `(deltas, closers_by_opener, open_at)`：每条语句的（开启数, 收尾数）、每个开启语句
    对应的收尾语句列表，以及处理该语句之前仍未收尾的开启语句。
    """
    stack: List[Tuple[int, bool]] = []
    deltas: List[Tuple[int, int]] = []
    closers_by_opener: Dict[int, List[int]] = {}
    open_at: Dict[int, Tuple[int, ...]] = {}
    in_case_at: Dict[int, bool] = {}
    for index, stmt in enumerate(statements):
        open_at[index] = tuple(opener for opener, _ in stack)
        in_case = any(is_case for _, is_case in stack)
        in_case_at[index] = in_case
        keywords = _leading_compound_keywords(stmt, branch_label=in_case)
        open_words = [word for word in keywords if COMPOUND_OPEN_RE.match(word)]
        openers = len(open_words)
        closers = len(keywords) - openers
        deltas.append((openers, closers))
        for word in open_words:
            stack.append((index, word.startswith("case")))
        for _ in range(closers):
            if stack:
                opener, _kind = stack.pop()
                closers_by_opener.setdefault(opener, []).append(index)
    return deltas, closers_by_opener, open_at, in_case_at


def _compound_provides_stdin(statements: List[str], start: int, structure) -> bool:
    """条件组所属复合命令**及其外层复合命令**的收尾语句上是否有输入重定向。

    条件位命令（`while ...; done < file` 的 `read`）读的是这条复合命令的 stdin，不该再要求
    各自封闭；外层 `while :; do … done < file` 同样把 stdin 传给了内层条件位。
    无关的后续兄弟复合命令（另一条 `if … fi < /dev/null`）不能替它豁免。
    """
    deltas, closers_by_opener, open_at = structure[:3]
    chain = list(open_at.get(start, ())) + [start] * deltas[start][0]
    for opener in chain:
        for closer in closers_by_opener.get(opener, []):
            text = _strip_comments(statements[closer]).strip()
            stages = _split_outside_quotes(text, ("|",))
            head = stages[0] if stages else ""
            if STDIN_REDIRECTION_RE.search(_mask_substitutions(_mask_quotes(head))):
                return True
    return False


def _split_outside_quotes(text: str, seps: Tuple[str, ...]) -> List[str]:
    """Split `text` on separators in `seps` outside quotes, ignoring `2>&1` / `>&2` / `&>`.

    Closed quotes, ANSI-C quotes, substitutions and balanced groups at recognized command
    positions (`_group_position`) are skipped as a unit; an unclosed group/substitution or
    a group at an unrecognized position is left to character-by-character scanning so it
    cannot swallow a later separator/command.
    """
    parts: List[str] = []
    buf: List[str] = []
    i = 0
    n = len(text)
    in_sq = False
    in_dq = False
    at_word_start = True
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
            if ch == "\\" and i + 1 < n:
                buf.append(text[i : i + 2])
                i += 2
                continue
            if text.startswith("$(", i):
                end, closed = _scan_balanced(text, i + 2, "(", ")")
                if closed:
                    buf.append(text[i:end])
                    i = end
                    continue
            if ch == "`":
                end, closed = _scan_backtick_end(text, i + 1)
                if closed:
                    buf.append(text[i:end])
                    i = end
                    continue
            buf.append(ch)
            if ch == '"':
                in_dq = False
            i += 1
            continue

        # 引号外：先处理反斜杠转义（使 `\'`、`\"`、`\$'`、`\(` 均为字面量）
        if ch == "\\" and i + 1 < n:
            cont = _backslash_newline_len(text, i)
            if cont:
                buf.append(text[i : i + cont])
                i += cont
                continue
            buf.append(text[i : i + 2])
            at_word_start = False
            i += 2
            continue
        if text.startswith("$'", i):
            end = _scan_ansi_c_quote_end(text, i + 2)
            buf.append(text[i:end])
            at_word_start = False
            i = end
            continue
        if ch == "'":
            in_sq = True
            at_word_start = False
            buf.append(ch)
            i += 1
            continue
        if ch == '"':
            in_dq = True
            at_word_start = False
            buf.append(ch)
            i += 1
            continue
        if text.startswith("$(", i) or (ch in "<>" and text.startswith("(", i + 1)):
            end, closed = _scan_balanced(text, i + 2, "(", ")")
            if closed:
                buf.append(text[i:end])
                at_word_start = False
                i = end
                continue
        if text.startswith("${", i):
            end, closed = _scan_balanced(text, i + 2, "{", "}")
            if closed:
                buf.append(text[i:end])
                at_word_start = False
                i = end
                continue
        if text.startswith("[[", i) and _test_command_position("".join(buf)):
            end = _double_bracket_end(text, i)
            if end > i + 2 and text[end - 2 : end] == "]]":
                buf.append(text[i:end])
                at_word_start = False
                i = end
                continue
        if at_word_start and ch == "#":
            newline = text.find("\n", i)
            end = n if newline == -1 else newline
            buf.append(text[i:end])
            at_word_start = False
            i = end
            continue
        # Do not treat `2>&1` / `&>` / `3<&0` as a statement separator.
        if text[i : i + 2] in ("<&", ">&", "&>"):
            buf.append(text[i : i + 2])
            at_word_start = True
            i += 2
            continue
        if ch == "`":
            end, closed = _scan_backtick_end(text, i + 1)
            if closed:
                buf.append(text[i:end])
                at_word_start = False
                i = end
                continue
        if ch == "(":
            if (
                text.startswith("((", i)
                and _strip_group_prefixes(_pipeline_stage(buf)).strip() == "for"
            ):
                # C 风格 `for ((init; cond; step))` 的算术头整体跳过（不放开普通 `for (...)`）。
                end, closed = _scan_balanced(text, i + 1, "(", ")")
                if closed:
                    buf.append(text[i:end])
                    at_word_start = True
                    i = end
                    continue
            # 先判是否命令组位置：不是组位置时整段括号不必配平扫描（未闭合 `(((...` 上
            # 否则会对每个 `(` 扫到文末，呈 O(k·n)）。
            if _group_position(buf):
                end, closed = _scan_balanced(text, i + 1, "(", ")")
                if closed:
                    buf.append(text[i:end])
                    at_word_start = True
                    i = end
                    continue
        if (
            ch == "{"
            and (i == 0 or text[i - 1].isspace() or text[i - 1] in ";|&(")
            and i + 1 < n
            and text[i + 1].isspace()
            and not "".join(buf).strip()
        ):
            end, closed = _scan_balanced(text, i + 1, "{", "}")
            if closed:
                buf.append(text[i:end])
                at_word_start = False
                i = end
                continue

        matched_sep = None
        for sep in ordered_seps:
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
            at_word_start = True
            continue

        buf.append(ch)
        at_word_start = ch.isspace() or ch in ";|&()<>"
        i += 1

    parts.append("".join(buf))
    return [p for p in parts if p.strip()]


def _decode_ansi_c_inner(inner: str) -> str:
    """解码 `$'...'` 内的 ANSI-C 转义（只用于静态分词，不执行脚本）。"""
    simple = {
        "a": "\a",
        "b": "\b",
        "e": "\x1b",
        "f": "\f",
        "n": "\n",
        "r": "\r",
        "t": "\t",
        "v": "\v",
        "\\": "\\",
        "'": "'",
        '"': '"',
        "?": "?",
    }
    out: List[str] = []
    i = 0
    n = len(inner)
    while i < n:
        ch = inner[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        if i + 1 >= n:
            out.append("\\")
            break
        nxt = inner[i + 1]
        if nxt in "\r\n":
            i += 2
            if nxt == "\r" and i < n and inner[i] == "\n":
                i += 1
            continue
        if nxt == "x" and i + 3 < n:
            digits = inner[i + 2 : i + 4]
            if re.fullmatch(r"[0-9A-Fa-f]{2}", digits):
                out.append(chr(int(digits, 16)))
                i += 4
                continue
        if nxt in "01234567":
            end = i + 1
            while end < n and end < i + 4 and inner[end] in "01234567":
                end += 1
            out.append(chr(int(inner[i + 1 : end], 8)))
            i = end
            continue
        if nxt in "uU":
            width = 4 if nxt == "u" else 8
            digits = inner[i + 2 : i + 2 + width]
            if len(digits) == width and re.fullmatch(r"[0-9A-Fa-f]+", digits):
                try:
                    out.append(chr(int(digits, 16)))
                except ValueError:
                    out.append("\\" + nxt + digits)
                i += 2 + width
                continue
        if nxt in simple:
            out.append(simple[nxt])
        else:
            out.append(nxt)
        i += 2
    return "".join(out)


def _replace_ansi_c_quotes(text: str) -> str:
    """把引号外的 `$'...'` 替换为等价单 token 的 shell 引用文本，保持词边界不变。"""
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            out.append(text[i : i + 2])
            i += 2
            continue
        if ch == "'":
            k = text.find("'", i + 1)
            end = n if k == -1 else k + 1
            out.append(text[i:end])
            i = end
            continue
        if ch == '"':
            start = i
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\":
                    i = min(i + 2, n)
                    continue
                if text.startswith("$(", i):
                    i, _ = _scan_balanced(text, i + 2, "(", ")")
                    continue
                if text[i] == "`":
                    end_bt, closed = _scan_backtick_end(text, i + 1)
                    i = end_bt if closed else i + 1
                    continue
                i += 1
            i = min(i + 1, n)
            out.append(text[start:i])
            continue
        if text.startswith("$'", i):
            end = _scan_ansi_c_quote_end(text, i + 2)
            closed = end > i + 2 and end <= n and text[end - 1] == "'"
            inner = text[i + 2 : end - 1] if closed else text[i + 2 : end]
            out.append(shlex.quote(_decode_ansi_c_inner(inner)))
            i = end
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _tokenize(segment: str) -> List[str]:
    """按 shell 规则分词；未加引号的 `$(...)` / 反引号先压成一个不含空白的占位。

    不压的话 `f=$(ls -t x | head -1)` 会被 shlex 拆成 `['f=$(ls', '-t', ...]`，紧随的 `-t`
    被 `_unwrap_prefixes` 当成命令名，看不出它只是个赋值。代价是替换里的文本对参数级检查
    （如 `.env` 字面量）不可见：`cat $(echo .env)` 不再命中 `.env` 读取提示。
    """
    segment = _replace_ansi_c_quotes(segment)
    try:
        return shlex.split(_mask_substitutions(segment, "$(_)"))
    except ValueError:
        return segment.split()


def _matches_credential_components(value: str) -> bool:
    """纯字符串判定：路径组件里是否出现凭据目录名（含通配前缀与 `.config/gh|gcloud`）。"""
    parts = [part for part in value.split("/") if part not in ("", ".", "..")]
    for position, part in enumerate(parts):
        lowered = part.lower()
        if lowered in CREDENTIAL_DIR_NAMES:
            return True
        if any(
            lowered.startswith(name)
            and len(lowered) > len(name)
            and lowered[len(name)] in "*?["
            for name in CREDENTIAL_DIR_NAMES
        ):
            return True
        if lowered == ".config" and position + 1 < len(parts):
            nxt = parts[position + 1].lower()
            if nxt in ("gh", "gcloud") or any(
                nxt.startswith(name)
                and len(nxt) > len(name)
                and nxt[len(name)] in "*?["
                for name in ("gh", "gcloud")
            ):
                return True
    return False


def _split_brace_alternatives(inner: str) -> List[str]:
    """按顶层逗号切 `{...}` 内的候选（嵌套花括号内的逗号不切）。"""
    parts: List[str] = []
    depth = 0
    start = 0
    for index, ch in enumerate(inner):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(inner[start:index])
            start = index + 1
    parts.append(inner[start:])
    return parts


def _has_expandable_brace(item: str) -> bool:
    """是否还残留可展开的顶层 `{a,b}`；用于把展开截断判为 fail-closed。"""
    index = 0
    n = len(item)
    while index < n:
        if item[index] == "{" and not (index > 0 and item[index - 1] == "$"):
            depth = 0
            cursor = index
            while cursor < n:
                ch = item[cursor]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        break
                cursor += 1
            if cursor < n and depth == 0:
                inner = item[index + 1 : cursor]
                if len(_split_brace_alternatives(inner)) > 1:
                    return True
        index += 1
    return False


def _expand_braces(
    token: str, max_depth: int = 2, max_results: int = 32, max_len: int = 1024
) -> Tuple[List[str], bool]:
    """展开顶层 `{a,b}` 列表；返回 (结果, 是否完整展开)，截断或深度耗尽时第二项为 False。"""
    results = [token]
    complete = True
    for _ in range(max_depth):
        expanded_any = False
        next_results: List[str] = []
        for item in results:
            found = None
            index = 0
            n = len(item)
            while index < n:
                if item[index] == "{" and not (index > 0 and item[index - 1] == "$"):
                    depth = 0
                    cursor = index
                    while cursor < n:
                        ch = item[cursor]
                        if ch == "{":
                            depth += 1
                        elif ch == "}":
                            depth -= 1
                            if depth == 0:
                                break
                        cursor += 1
                    if cursor < n and depth == 0:
                        inner = item[index + 1 : cursor]
                        parts = _split_brace_alternatives(inner)
                        if len(parts) > 1:
                            found = item[:index], parts, item[cursor + 1 :]
                            break
                index += 1
            if found is None:
                next_results.append(item)
                continue
            expanded_any = True
            prefix, parts, suffix = found
            for part in parts:
                candidate = prefix + part + suffix
                if len(candidate) > max_len:
                    complete = False
                    continue
                next_results.append(candidate)
                if len(next_results) >= max_results:
                    complete = False
                    break
            if len(next_results) >= max_results:
                break
        results = next_results[:max_results]
        if not expanded_any:
            break
    if any(_has_expandable_brace(item) for item in results):
        complete = False
    return results, complete


def _resolve_path_with_suffix(candidate: str, cwd: str, tilde_known: bool) -> Optional[str]:
    """把候选路径的最近存在祖先 realpath 后拼回尚未创建的后缀；无存在祖先返回 None。"""
    if not candidate or "://" in candidate or candidate.startswith("-") or len(candidate) > 4096:
        return None
    if candidate.startswith("~"):
        if not tilde_known:
            return None
        expanded = os.path.expanduser(candidate)
        if expanded.startswith("~"):
            return None
        value = expanded
    else:
        value = candidate
    if not os.path.isabs(value):
        if not cwd:
            return None
        value = os.path.join(cwd, value)
    probe = value.rstrip("/") or "/"
    tail: List[str] = []
    while not os.path.lexists(probe):
        parent = os.path.dirname(probe)
        if parent == probe or not parent:
            return None
        name = os.path.basename(probe)
        if name:
            tail.append(name)
        probe = parent
    resolved = os.path.realpath(probe)
    for part in reversed(tail):
        resolved = os.path.join(resolved, part)
    return resolved


def _has_credential_path(
    text: str, cwd: Optional[str] = None, tilde_known: bool = True
) -> bool:
    """凭据目录是否出现为绝对/主目录/带子项路径，或 shell 参数中的裸相对目录组件。

    给了 `cwd` 时还对路径形态候选做 realpath 复查（软链别名、花括号展开）；探测次数有
    O(1) 上界，达到 `MAX_CRED_REALPATH_PROBES`/`MAX_CRED_LSTAT_PROBES` 即 fail-closed 返回 True。
    """
    if SENSITIVE_DIR_RE.search(text):
        return True
    seen: set = set()
    realpath_probes = 0
    lstat_probes = 0
    for token in _tokenize(text):
        candidates = [token]
        if "=" in token:
            candidates.append(token.split("=", 1)[1])
        for candidate in candidates:
            expanded, complete = _expand_braces(candidate.strip("\"'"))
            if not complete:
                return True
            for value in expanded:
                if "://" in value:
                    continue
                if _matches_credential_components(value):
                    return True
                if not cwd:
                    continue
                if not value or "://" in value or value.startswith("-") or len(value) > 4096:
                    continue
                if value in seen:
                    continue
                seen.add(value)
                if "/" in value or value.startswith("~"):
                    need_realpath = True
                else:
                    if lstat_probes >= MAX_CRED_LSTAT_PROBES:
                        return True
                    lstat_probes += 1
                    need_realpath = os.path.islink(os.path.join(cwd, value))
                if not need_realpath:
                    continue
                if realpath_probes >= MAX_CRED_REALPATH_PROBES:
                    return True
                realpath_probes += 1
                resolved = _resolve_path_with_suffix(value, cwd, tilde_known)
                if resolved and (
                    SENSITIVE_DIR_RE.search(resolved)
                    or _matches_credential_components(resolved)
                ):
                    return True
    return False


def _scan_for_group(text: str, executable: bool) -> Optional[Tuple[int, int]]:
    """在顶层（跳过引号/转义/替换/反引号）找第一个目标 `(` 及其配对结束位置（end 在 `)` 之后）。

    executable=True 认可执行命令组（直接 `(`、控制前缀后、case 标签后），数组赋值 `name=(` 不算；
    executable=False 只认数组赋值组。
    """
    n = len(text)
    i = 0
    stage_start = 0
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if text.startswith("$'", i):
            i = _scan_ansi_c_quote_end(text, i + 2)
            continue
        if ch == "'":
            k = text.find("'", i + 1)
            i = n if k == -1 else k + 1
            continue
        if ch == '"':
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\":
                    i = min(i + 2, n)
                    continue
                if text.startswith("$(", i):
                    i, _ = _scan_balanced(text, i + 2, "(", ")")
                    continue
                if text[i] == "`":
                    end_bt, closed_bt = _scan_backtick_end(text, i + 1)
                    if closed_bt:
                        i = end_bt
                        continue
                i += 1
            i = min(i + 1, n)
            continue
        if ch == "`":
            end_bt, closed_bt = _scan_backtick_end(text, i + 1)
            if closed_bt:
                i = end_bt
                continue
            i += 1
            continue
        if text.startswith("$(", i) or (ch in "<>" and text.startswith("(", i + 1)):
            i, _ = _scan_balanced(text, i + 2, "(", ")")
            continue
        if ch == "|":
            # 只切当前 pipeline stage（`_pipeline_stage` 的最后一个 `|` 之后），
            # 避免为每个 `(` 重新切片/正则整个前缀（O(k·n)）。
            stage_start = i + 1
            i += 1
            continue
        if ch == "(":
            prefix = text[stage_start:i]
            executable_here = _group_position([prefix], allow_array=False)
            target = executable_here if executable else (
                not executable_here and _group_position([prefix], allow_array=True)
            )
            if target:
                end, closed = _scan_balanced(text, i + 1, "(", ")")
                if closed:
                    return i, end
            i += 1
            continue
        i += 1
    return None


def _split_group(text: str) -> Optional[Tuple[str, str, str]]:
    """找语句中位于可执行命令分组位置的 `( ... )`（或开头 `{ ... }`），返回 (head, 组内命令, 尾部)。

    可执行位置：直接 `(`、控制前缀（`if`/`then`/`elif`/`else`/`while`/`until`/`do`/`!`/`time [-p]`）
    后、case 模式标签（`case x in x) (...)` / 后续分支 ` y) (...)`）后；扫描跳过引号/转义/替换/
    反引号。数组赋值 `name=(` 不是命令组（由 `_array_assignment_remainder` 当数据去掉，不递归）。
    `head` 是 group 起点前的原始文本（`{ ... }` 开头时为空），由调用方扫描其中的替换与敏感路径。
    """
    stripped = text.strip()
    if stripped.startswith("{"):
        if len(stripped) > 1 and stripped[1].isspace():
            end, closed = _scan_balanced(stripped, 1, "{", "}")
            if closed:
                inner = stripped[1 : end - 1].strip().rstrip(";").strip()
                return "", inner, stripped[end:]
        return None
    span = _scan_for_group(stripped, executable=True)
    if span is None:
        return None
    start, end = span
    inner = stripped[start + 1 : end - 1].strip().rstrip(";").strip()
    return stripped[:start], inner, stripped[end:]


def _array_assignment_remainder(text: str) -> Optional[str]:
    """语句中有数组赋值组 `name=( ... )` 时，返回去掉数组内容的语句（`name=` + 组后尾部）。

    数组内容只是数据，不递归为命令；去掉后仍按常规 token 规则检查其余部分（赋值名、尾部命令等）。
    """
    stripped = text.strip()
    span = _scan_for_group(stripped, executable=False)
    if span is None:
        return None
    start, end = span
    return stripped[:start] + stripped[end:]


def _unwrap_prefixes(
    tokens: List[str],
) -> Tuple[str, List[str], bool, bool, bool]:
    """Strip env assignments and wrappers; also report bare `env` (environment dump)."""
    i = 0
    has_timeout = False
    env_from = None
    env_unparsed = False
    env_values: dict = {}
    while i < len(tokens):
        tok = tokens[i]
        compact_func = re.match(r"^[^\s;|&<>()]+\(\)\{", tok)
        if compact_func:
            rest = tok[compact_func.end() :]
            if rest:
                tokens[i] = rest
            else:
                i += 1
            continue
        compact_control = re.match(r"^(if|while|until|elif)\(", tok)
        if compact_control:
            rest = tok[compact_control.end() :]
            if rest.endswith(")") and rest.count(")") > rest.count("("):
                rest = rest[:-1]
            if rest:
                tokens[i] = rest
            else:
                i += 1
            continue
        if tok == "function":
            # `function f { ... }` / `function f() { ... }` 的头部不是命令。
            i += 1
            if i < len(tokens):
                i += 1
                if i < len(tokens) and tokens[i] == "()":
                    i += 1
            continue
        # 子 shell `(cmd ...)`、花括号组 `{ cmd; }` 与取反 `! cmd` 的记号前缀不是命令名。
        stripped = tok.lstrip("({!}")
        if stripped != tok:
            if not stripped:
                i += 1
                continue
            tokens[i] = tok = stripped
        if re.fullmatch(r"[^\s;|&<>()]+\(\)", tok) or tok == "()":
            # 函数定义头 `f()` / `f ()`。
            i += 1
            continue
        if (
            i + 1 < len(tokens)
            and tokens[i + 1] == "()"
            and re.fullmatch(r"[^\s;|&<>()]+", tok)
        ):
            # `f () { ... }` 被 shlex 拆成名字与独立 `()` 两个 token。
            i += 2
            continue
        if REDIRECT_TOKEN_RE.fullmatch(tok):
            # 独立的重定向符：紧跟其后的 token 是重定向目标，不是命令。
            i += 2 if i + 1 < len(tokens) else 1
            continue
        if REDIRECT_PREFIX_RE.match(tok):
            i += 1
            continue
        if "=" in tok and not tok.startswith("-") and re.match(r"^[A-Za-z_][A-Za-z0-9_]*\+?=", tok):
            name, sep, value = tok.partition("=")
            if name.endswith("+"):
                name = name[:-1]
                env_values[name] = env_values.get(name, "") + value
            else:
                env_values[name] = value
            i += 1
            continue
        base = os.path.basename(tok)
        if base == "busybox":
            # busybox <applet> ... 等价于直接执行 applet；查询类参数（--list*/--help/--install）
            # 不分发 applet，按无可执行命令处理。
            i += 1
            if i < len(tokens) and tokens[i] == "--":
                i += 1
            if i >= len(tokens):
                continue
            nxt = tokens[i]
            if (
                nxt.startswith("--list")
                or nxt == "--help"
                or nxt == "--install"
                or nxt.startswith("--install=")
            ):
                return "", [], has_timeout, False, env_unparsed
            continue
        if base in ("timeout", "gtimeout"):
            i += 1
            # 跳过选项：`--` 结束选项；`-k`/`-s`/`--kill-after`/`--signal` 消耗下一 token，
            # 紧贴写法（-k5/-sTERM）与 `=` 写法（--kill-after=5）只消耗自身。
            while i < len(tokens) and tokens[i].startswith("-"):
                flag = tokens[i]
                if flag == "--":
                    i += 1
                    break
                if flag in ("-k", "-s", "--kill-after", "--signal"):
                    i += 2 if i + 1 < len(tokens) else 1
                else:
                    i += 1
            if i >= len(tokens):
                continue
            duration = tokens[i]
            if _TIMEOUT_DURATION_RE.match(duration):
                i += 1
                try:
                    value = float(duration.rstrip("smhdSMHD"))
                except ValueError:
                    value = 0.0
                # 只有有限正时长才满足硬超时要求；0/非有限的消耗但不置位（OR 累积）。
                if math.isfinite(value) and value > 0:
                    has_timeout = True
            elif _NONFINITE_TIMEOUT_RE.match(duration):
                i += 1
            # 否则是缺失时长（`timeout curl ...`）：不消耗、不置位，下一轮把 curl 当命令词。
            continue
        if base in PREFIX_WRAPPERS:
            i += 1
            if base == "env":
                while i < len(tokens) and tokens[i].startswith("-"):
                    tok = tokens[i]
                    if tok == "--":
                        i += 1
                        if i < len(tokens) and tokens[i] == "-":
                            i += 1
                        break
                    split = _env_split_string_value(tokens, i)
                    if split is not None:
                        split_value, next_i = split
                        env_map = dict(os.environ)
                        env_map.update(env_values)
                        expanded = _split_env_string(split_value, env_map)
                        if expanded is None:
                            env_unparsed = True
                            i = next_i
                            continue
                        tokens[i:next_i] = expanded
                        continue
                    value_flag = tok.split("=", 1)[0]
                    if (
                        value_flag in ENV_VALUE_FLAGS
                        or _short_option_consumes_next(tok, ENV_VALUE_FLAGS)
                    ):
                        i += 1 if "=" in tok or i + 1 >= len(tokens) else 2
                    else:
                        i += 1
                env_from = i
                continue
            if base == "command":
                probe = i
                while probe < len(tokens) and tokens[probe].startswith("-"):
                    if (
                        not tokens[probe].startswith("--")
                        and ("v" in tokens[probe][1:] or "V" in tokens[probe][1:])
                    ):
                        # `command -v/-V name` 只查询命令是否存在/类型，不执行 name。
                        return "", [], has_timeout, False, env_unparsed
                    probe += 1
            while i < len(tokens) and tokens[i].startswith("-"):
                if (
                    base == "sudo"
                    and _short_option_consumes_next(tokens[i], SUDO_VALUE_FLAGS)
                    and i + 1 < len(tokens)
                ):
                    i += 2
                elif (
                    base == "doas"
                    and _short_option_consumes_next(tokens[i], DOAS_VALUE_FLAGS)
                    and i + 1 < len(tokens)
                ):
                    i += 2
                elif base == "stdbuf" and tokens[i] in STDBUF_VALUE_FLAGS and i + 1 < len(tokens):
                    i += 2
                elif base == "nice" and tokens[i] == "-n" and i + 1 < len(tokens):
                    i += 2
                elif (
                    base == "xargs"
                    and _short_option_consumes_next(tokens[i], XARGS_VALUE_FLAGS)
                    and i + 1 < len(tokens)
                ):
                    i += 2
                else:
                    i += 1
            continue
        if base in ("do", "then", "else", "elif", "if", "while", "until"):
            # 控制流关键字不是命令；条件位 / then 后的真实命令在它后面。
            i += 1
            continue
        if base in ("fi", "done", "esac"):
            i += 1
            continue
        if base in ("for", "select"):
            # `for/select <变量> in ...` 整段只是循环头，变量/词表不是命令。
            return "", [], has_timeout, False, env_unparsed
        if base == "case":
            # `case <词> in <pat>) <命令>`：跳过主语和首个模式标签，命令仍要检查。
            i += 1
            while i < len(tokens) and tokens[i] != "in":
                i += 1
            if i >= len(tokens):
                return "", [], has_timeout, False, env_unparsed
            i += 1
            while i < len(tokens):
                token = tokens[i]
                if token.startswith(")"):
                    rest = token[1:]
                    if rest:
                        tokens[i] = rest
                    else:
                        i += 1
                    break
                if token.endswith(")"):
                    i += 1
                    break
                close = token.find(")")
                if close >= 0:
                    if i + 1 < len(tokens) and tokens[i + 1].startswith(")"):
                        i += 1
                        continue
                    rest = token[close + 1 :]
                    tokens[i] = rest
                    if rest:
                        break
                    i += 1
                    break
                i += 1
            else:
                return "", [], has_timeout, False, env_unparsed
            continue
        case_label = re.match(r"^[^()\s]+\)", tok)
        if case_label and not tok.startswith("$("):
            # 分支被 `;;` / 换行切开后的 `pat)` 标签。
            rest = tok[case_label.end() :]
            if rest:
                tokens[i] = rest
            else:
                i += 1
            continue
        return base, tokens[i + 1 :], has_timeout, False, env_unparsed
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
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*\+?=", token):
                index += 1
                continue
            env_dump = False
            break
    if env_unparsed:
        return "", [], has_timeout, False, True
    return "", [], has_timeout, env_dump, False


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
                    value = m.group(1) if m.group(1) is not None else m.group(2)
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


def _git_long_option(arg: str, long_options: Tuple[str, ...]) -> Optional[str]:
    """把 `--name[=value]`（精确或 git 风格唯一前缀）解析为已知长选项名。"""
    if not arg.startswith("--") or arg == "--":
        return None
    name = arg[2:].split("=", 1)[0]
    if not name:
        return None
    if name in long_options:
        return name
    matches = [opt for opt in long_options if opt.startswith(name)]
    return matches[0] if len(matches) == 1 else None


def _git_scan_options(
    args: List[str],
    long_options: Tuple[str, ...],
    value_long: Tuple[str, ...] = (),
    value_short: str = "",
) -> Tuple[List[str], List[str], List[str], int]:
    """解析 `--` 之前的选项：返回 (长选项名, 短选项字母, 位置参数, `--` 下标)。"""
    longs: List[str] = []
    shorts: List[str] = []
    positionals: List[str] = []
    i = 0
    n = len(args)
    while i < n:
        arg = args[i]
        if REDIRECT_TOKEN_RE.fullmatch(arg):
            i += 2
            continue
        if REDIRECT_PREFIX_RE.match(arg):
            i += 1
            continue
        if arg == "--":
            return longs, shorts, positionals, i
        if arg.startswith("--"):
            name = _git_long_option(arg, long_options)
            if name is not None:
                longs.append(name)
                if name in value_long and "=" not in arg and i + 1 < n:
                    i += 1
            i += 1
            continue
        if arg.startswith("-") and arg != "-":
            letters = arg[1:]
            j = 0
            while j < len(letters):
                ch = letters[j]
                shorts.append(ch)
                if ch in value_short:
                    if j == len(letters) - 1 and i + 1 < n:
                        i += 1
                    break
                j += 1
            i += 1
            continue
        positionals.append(arg)
        i += 1
    return longs, shorts, positionals, -1


def _git_non_redirect_args(args: List[str]) -> List[str]:
    """去掉重定向 token 及其目标，只留下可作参数/路径的 token。"""
    out: List[str] = []
    i = 0
    while i < len(args):
        arg = args[i]
        if REDIRECT_TOKEN_RE.fullmatch(arg):
            i += 2
            continue
        if REDIRECT_PREFIX_RE.match(arg):
            i += 1
            continue
        out.append(arg)
        i += 1
    return out


def _scan_git_commit_diff(
    cwd: str, args: List[str], ctx: Optional[_EvalContext] = None
) -> Optional[Decision]:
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
        if ctx is not None:
            remaining = ctx.remaining()
            if remaining <= 0:
                return _deny(
                    "无法完成 git 提交前的暂存变更密钥扫描（超出时间预算），已阻断。",
                    "git.commit_scan_failed",
                    "git",
                )
            timeout = min(4.0, remaining)
        else:
            timeout = 4.0
        try:
            proc = subprocess.run(
                dcmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return _deny(
                "无法完成 git 提交前的暂存变更密钥扫描（git 不可用或超时），已阻断。",
                "git.commit_scan_failed",
                "git",
            )
        if proc.returncode != 0:
            return _deny(
                f"无法完成 git 提交前的暂存变更密钥扫描（git diff 退出码 {proc.returncode}），已阻断。",
                "git.commit_scan_failed",
                "git",
            )
        if proc.stdout:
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
    longs, shorts, _, _ = _git_scan_options(
        sub_args, GIT_RESTORE_LONG_OPTIONS, GIT_RESTORE_VALUE_LONG_OPTIONS, "sU"
    )
    staged = "staged" in longs or "S" in shorts
    worktree = "worktree" in longs or "W" in shorts
    return staged and not worktree


def _git_ref_exists(
    repo_cwd: str, ref: str, ctx: Optional[_EvalContext] = None
) -> bool:
    """只读 `git rev-parse --verify` 能证明 `<ref>^{commit}` 时，才视为可切分支的 ref。"""
    proc = _run_git_ro(
        repo_cwd, ["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], ctx=ctx
    )
    return proc is not None and proc.returncode == 0


def _git_discard_worktree(
    sub: str, sub_args: List[str], cwd: str, ctx: Optional[_EvalContext] = None
) -> bool:
    """是否丢弃工作区修改：restore 非纯 staged；switch/checkout 强切；checkout 裸 pathspec。"""
    if sub == "restore":
        return not _git_staged_only(sub_args)
    if sub == "switch":
        longs, shorts, _, _ = _git_scan_options(
            sub_args, GIT_SWITCH_LONG_OPTIONS, GIT_SWITCH_VALUE_LONG_OPTIONS, "cC"
        )
        return "force" in longs or "discard-changes" in longs or "f" in shorts
    if sub == "checkout":
        longs, shorts, positionals, dash = _git_scan_options(
            sub_args, GIT_CHECKOUT_LONG_OPTIONS, GIT_CHECKOUT_VALUE_LONG_OPTIONS, "bBU"
        )
        if dash >= 0 and _git_non_redirect_args(sub_args[dash + 1 :]):
            return True
        if "force" in longs or "f" in shorts:
            return True
        path_mode = set(longs).intersection(GIT_CHECKOUT_PATH_OPTIONS) or set(shorts).intersection(("2", "3", "p"))
        if path_mode or len(positionals) >= 2:
            return True
        if len(positionals) == 1:
            # 不用 cwd 下文件是否存在来放行：worktree/env 改写可绕过；只有 git 证明是 ref 才放行。
            return not _git_ref_exists(cwd, positionals[0], ctx=ctx)
        return False
    return False


def _check_git_action(
    args: List[str], cwd: str, ctx: Optional[_EvalContext] = None
) -> Optional[Decision]:
    """Return a Decision for git subcommands, or None when no rule applies."""
    target_cwd, i = _split_git_global_args(cwd, args)
    if i >= len(args):
        return None

    sub = args[i]
    sub_args = args[i + 1 :]

    # commit 的密钥扫描命中仍优先 deny；未命中则确认（须用户明确要求，§7）。
    if sub == "commit":
        hit = _scan_git_commit_diff(cwd, args, ctx=ctx)
        if hit is not None:
            return hit
        return _ask(
            "执行 `git commit` 须在用户明确要求时提交，请确认（§7）。", "git.commit", "git"
        )

    if sub == "push":
        return _ask("执行 `git push` 须经用户明确要求或确认（§7）。", "git.push", "git")

    if sub == "reset":
        longs, _, _, _ = _git_scan_options(
            sub_args, GIT_RESET_LONG_OPTIONS, GIT_RESET_VALUE_LONG_OPTIONS, "U"
        )
        if "hard" in longs:
            return _ask("执行 `git reset --hard` 会丢弃未提交改动，请确认（§1）。", "git.reset_hard", "git")

    if sub == "rebase":
        return _ask("执行 `git rebase` 会改写提交历史，请确认（§1）。", "git.rebase", "git")

    if sub == "filter-branch":
        return _ask(
            "执行 `git filter-branch` 会批量改写提交历史，请确认（§1）。",
            "git.filter_branch",
            "git",
        )

    if sub == "update-ref":
        longs, shorts, _, _ = _git_scan_options(
            sub_args, GIT_UPDATE_REF_LONG_OPTIONS, (), "m"
        )
        if "delete" in longs or "d" in shorts:
            return _ask(
                "执行 `git update-ref -d/--delete` 会删除引用，请确认（§1）。",
                "git.update_ref_delete",
                "git",
            )

    if sub == "worktree" and sub_args and sub_args[0] == "remove":
        longs, shorts, _, _ = _git_scan_options(
            sub_args[1:], GIT_WORKTREE_REMOVE_LONG_OPTIONS
        )
        if "force" in longs or "f" in shorts:
            return _ask(
                "执行 `git worktree remove --force/-f` 会强制删除工作树，请确认（§1）。",
                "git.worktree_remove_force",
                "git",
            )

    if sub == "clean":
        longs, shorts, _, _ = _git_scan_options(
            sub_args, GIT_CLEAN_LONG_OPTIONS, GIT_CLEAN_VALUE_LONG_OPTIONS, "e"
        )
        has_force = "force" in longs or "f" in shorts
        has_dry = "dry-run" in longs or "n" in shorts
        if has_force and not has_dry:
            return _ask("执行 `git clean -f` 会永久删除未跟踪文件，请确认（§1）。", "git.clean_force", "git")

    # restore 只要会改工作区就确认（纯 --staged/-S 可逆放行）；switch/checkout 的强切、
    # 整树路径与裸 pathspec 同样会丢弃工作区修改，统一确认（§1）。
    if sub in ("checkout", "restore", "switch") and _git_discard_worktree(
        sub, sub_args, target_cwd, ctx=ctx
    ):
        return _ask(
            f"执行 `git {sub}` 会丢弃工作区修改且不可逆，请确认（§1）。",
            "git.discard_worktree",
            "git",
        )

    if sub == "stash" and any(a in ("drop", "clear") for a in sub_args):
        return _ask("执行 `git stash drop/clear` 不可逆，请确认（§1）。", "git.stash_drop", "git")

    if sub == "branch":
        longs, shorts, _, _ = _git_scan_options(
            sub_args, GIT_BRANCH_LONG_OPTIONS, GIT_BRANCH_VALUE_LONG_OPTIONS, "u"
        )
        if "D" in shorts or (
            ("delete" in longs or "d" in shorts) and ("force" in longs or "f" in shorts)
        ):
            return _ask(
                "执行 `git branch -D/--delete --force` 会强制删除分支，请确认（§1）。",
                "git.branch_delete",
                "git",
            )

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
    # 不信任 TMPDIR 指向任意宽目录（HOME/cwd）；只认固定系统临时根与 macOS 固定模式。
    return any(_rel_subpath(resolved_path, r) is not None for r in RM_TEMP_ROOTS)


def _run_git_ro(
    repo_root: str, git_args: List[str], ctx: Optional[_EvalContext] = None
) -> Optional[subprocess.CompletedProcess[str]]:
    """Run a read-only git query with short timeout; returns None on error/timeout/预算耗尽。"""
    cache_key = (repo_root, tuple(git_args))
    if ctx is not None:
        if cache_key in ctx.git_cache:
            return ctx.git_cache[cache_key]
        remaining = ctx.remaining()
        if remaining <= 0:
            return None
        timeout = min(2.0, remaining)
    else:
        timeout = 2.0
    try:
        proc: Optional[subprocess.CompletedProcess[str]] = subprocess.run(
            ["git", "-C", repo_root, *git_args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        proc = None
    if ctx is not None:
        ctx.git_cache[cache_key] = proc
    return proc


def _is_git_safe_rm_target(
    target_real: str,
    exists: bool,
    is_dir: bool,
    ctx: Optional[_EvalContext] = None,
) -> bool:
    """In Git repos, allow `.gitignore`-only targets and clean tracked single files."""
    probe = target_real if (exists and is_dir) else os.path.dirname(target_real)
    while probe and not os.path.isdir(probe):
        parent = os.path.dirname(probe)
        if parent == probe:
            break
        probe = parent
    if not probe or not os.path.isdir(probe):
        return False

    top = _run_git_ro(probe, ["rev-parse", "--show-toplevel"], ctx=ctx)
    if top is None:
        # git 不可用、超时或预算耗尽：无法证明目标安全，按高危确认（fail-closed）。
        return False
    if top.returncode != 0:
        # Outside a Git repo, deleting an existing single file/symlink inside cwd is bounded.
        return exists and not is_dir

    repo_root = os.path.realpath(top.stdout.strip())
    repo_rel = _rel_subpath(target_real, repo_root)
    if repo_rel is None:
        return False
    repo_rel_posix = repo_rel.replace(os.sep, "/")
    if ".git" in repo_rel_posix.split("/"):
        return False

    ign = _run_git_ro(repo_root, ["check-ignore", "-q", "--", repo_rel_posix], ctx=ctx)
    if ign is None:
        return False
    if ign.returncode == 0:
        if not is_dir:
            return True
        ls = _run_git_ro(repo_root, ["ls-files", "--", repo_rel_posix], ctx=ctx)
        st = _run_git_ro(
            repo_root,
            ["status", "--porcelain", "--untracked-files=all", "--", repo_rel_posix],
            ctx=ctx,
        )
        return (
            ls is not None and ls.returncode == 0 and not ls.stdout.strip()
            and st is not None and st.returncode == 0 and not st.stdout.strip()
        )

    if exists and not is_dir:
        ls = _run_git_ro(repo_root, ["ls-files", "--", repo_rel_posix], ctx=ctx)
        st = _run_git_ro(repo_root, ["status", "--porcelain", "--", repo_rel_posix], ctx=ctx)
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


def _confirm_exempt(rule_id: str, ctx: Optional[_EvalContext] = None) -> bool:
    """`confirm_exempt` 命中：精确规则、`category`、`category.*` 或 `*`（保护规则永不免）。"""
    if rule_id in EXEMPT_PROTECTED_RULES:
        return False
    config = ctx.get_allow_config() if ctx is not None else _allow_config()
    entries = config.get("confirm_exempt")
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


def _audit_token_spans(text: str) -> List[Tuple[int, int]]:
    """引号/转义感知的空白分词，返回原文 span（只替换 span，保持原分隔形态）。"""
    spans: List[Tuple[int, int]] = []
    i = 0
    n = len(text)
    while i < n:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        start = i
        while i < n and not text[i].isspace():
            ch = text[i]
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if text.startswith("$'", i):
                i = _scan_ansi_c_quote_end(text, i + 2)
                continue
            if text.startswith("${", i):
                i, _ = _scan_balanced(text, i + 2, "{", "}")
                continue
            if ch == "'":
                k = text.find("'", i + 1)
                i = n if k == -1 else k + 1
                continue
            if ch == '"':
                i += 1
                while i < n and text[i] != '"':
                    if text[i] == "\\":
                        i = min(i + 2, n)
                        continue
                    if text.startswith("$(", i):
                        i, _ = _scan_balanced(text, i + 2, "(", ")")
                        continue
                    if text[i] == "`":
                        end_bt, closed = _scan_backtick_end(text, i + 1)
                        i = end_bt if closed else i + 1
                        continue
                    i += 1
                i = min(i + 1, n)
                continue
            i += 1
        spans.append((start, i))
    return spans


def _is_audit_pathlike(value: str) -> bool:
    if not value or "://" in value:
        return False
    if value.startswith(("/", "./", "../", "~/", "~")):
        return "/" in value
    if "/" not in value:
        return False
    parts = [part for part in value.split("/") if part]
    return len(parts) >= 2 and all(
        re.fullmatch(r"[A-Za-z0-9_. -]+", part) for part in parts
    )


def _audit_path_is_sensitive(value: str) -> bool:
    if len(value) >= 24 and _shannon_entropy(value) >= 4.5:
        return True
    shortish = 0
    for part in value.split("/"):
        if not part:
            continue
        entropy = _shannon_entropy(part)
        if (len(part) >= 24 and entropy >= 3.5) or (
            len(part) >= 12 and entropy >= 4.0
        ):
            return True
        if len(part) >= 8 and entropy >= 3.0:
            shortish += 1
    return shortish >= 3


def _audit_redact_path_text(value: str) -> str:
    if _is_audit_pathlike(value):
        if _audit_path_is_sensitive(value):
            return "[REDACTED]"
        return value
    if (
        len(value) >= 24
        and not PLACEHOLDER_VALUE_RE.match(value)
        and _shannon_entropy(value) >= 3.5
    ):
        return "[REDACTED]"
    return value


def _audit_exempt(decision: Decision, cmd: str, cwd: str) -> None:
    """豁免的 force_ask 记一行审计，替代弹窗留痕；日志写失败静默，不影响判定结果。"""
    def redact_token(token: str) -> str:
        key, sep, raw = token.partition("=")
        value = (raw if sep else token).strip("\"'")
        if _is_audit_pathlike(value):
            if _audit_path_is_sensitive(value):
                replacement = "[REDACTED]"
                if sep:
                    return key + sep + raw.replace(value, replacement, 1)
                return token.replace(value, replacement, 1)
            return token
        if (
            len(value) >= 24
            and not PLACEHOLDER_VALUE_RE.match(value)
            and _shannon_entropy(value) >= 3.5
        ):
            if sep:
                return key + sep + raw.replace(value, "[REDACTED]", 1)
            return "[REDACTED]"
        return token

    redacted = cmd
    for _, pattern in SECRET_PATTERNS:
        redacted = pattern.sub("[REDACTED]", redacted)
    parts: List[str] = []
    last = 0
    for start, end in _audit_token_spans(redacted):
        parts.append(redacted[last:start])
        parts.append(redact_token(redacted[start:end]))
        last = end
    parts.append(redacted[last:])
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "rule_id": decision.rule_id,
        "category": decision.category,
        "cwd": _audit_redact_path_text(cwd),
        "command": "".join(parts)[:AUDIT_COMMAND_LIMIT],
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
    ctx: Optional[_EvalContext] = None,
) -> Optional[Decision]:
    if decision is None or decision.decision != "force_ask" or not _confirm_exempt(decision.rule_id, ctx=ctx):
        return decision
    if pending_audits is None:
        _audit_exempt(decision, cmd, cwd)
    else:
        pending_audits.append((decision, cmd, cwd))
    return None


def _flush_exempt_audits(pending_audits: List[Tuple[Decision, str, str]]) -> None:
    """把一轮评估收集到的豁免审计统一落盘，仅在最终放行时写入。"""
    for decision, cmd, cwd in pending_audits:
        _audit_exempt(decision, cmd, cwd)


def _rm_allow_prefixes(ctx: Optional[_EvalContext] = None) -> Tuple[str, ...]:
    """读取 `rm_allow_prefixes`：绝对目录前缀，删其内部跳过确认；`~` 按当前 HOME 展开。"""
    if ctx is not None and ctx.rm_allow_prefixes is not None:
        return ctx.rm_allow_prefixes
    config = ctx.get_allow_config() if ctx is not None else _allow_config()
    raw = config.get("rm_allow_prefixes")
    if not isinstance(raw, list):
        if ctx is not None:
            ctx.rm_allow_prefixes = ()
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
        if _has_credential_path(resolved):
            continue
        prefixes.append(resolved)
    result = tuple(prefixes)
    if ctx is not None:
        ctx.rm_allow_prefixes = result
    return result


def _rm_target_is_disposable(
    target: str,
    cwd: str,
    tilde_known: bool = True,
    ctx: Optional[_EvalContext] = None,
) -> bool:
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
    if _has_credential_path(target, cwd=cwd, tilde_known=tilde_known) or _has_credential_path(
        target_real, cwd=cwd, tilde_known=tilde_known
    ):
        return False
    if any(_rel_subpath(target_real, p) is not None for p in _rm_allow_prefixes(ctx)):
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

    return _is_git_safe_rm_target(target_real, exists=exists, is_dir=is_dir, ctx=ctx)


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


def _check_rm_force(
    args: List[str],
    cwd: str,
    tilde_known: bool = True,
    ctx: Optional[_EvalContext] = None,
) -> Optional[Decision]:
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
    if targets and all(
        _rm_target_is_disposable(t, cwd, tilde_known, ctx=ctx) for t in targets
    ):
        return None
    reason = "执行递归删除 `rm -r`/`rm -rf` 属于不可逆高危操作，请确认（§1）。"
    if targets:
        shown = "、".join(_describe_rm_target(t, cwd, tilde_known) for t in targets[:3])
        if len(targets) > 3:
            shown += f" 等共 {len(targets)} 个目标"
        reason = f"{reason}目标：{shown}"
    return _ask(reason, "destructive.rm_rf", "destructive")


def _check_find_delete(
    args: List[str],
    cwd: str,
    tilde_known: bool = True,
    pending_audits: Optional[List[Tuple[Decision, str, str]]] = None,
    _depth: int = 0,
    _ctx: Optional[_EvalContext] = None,
) -> Optional[Decision]:
    """`find -delete` 与 `-exec/-execdir/-ok/-okdir` 等同批量删除，不能因不写 rm 就放行。

    循环扫描全部参数（不因首个 `-exec` 停止）；shell/eval/su 的 exec 命令用
    `shlex.join` 保留 argv 边界后递归评估。
    """
    best: Optional[Decision] = None
    index = 0
    while index < len(args):
        if _ctx is not None and _ctx.remaining() <= 0:
            return best or _ask(
                "命令静态检查超出时间预算（6s），无法完成扫描，请确认（fail-closed）。",
                "hook.budget_exceeded",
                "hook",
            )
        arg = args[index]
        index += 1
        if arg == "-delete":
            hit = _ask(
                "`find -delete` / `-exec rm` 会批量删除文件，请确认（§1）。",
                "destructive.find_delete",
                "destructive",
            )
            if best is None:
                best = hit
            continue
        if arg not in ("-exec", "-execdir", "-ok", "-okdir"):
            continue
        exec_tokens: List[str] = []
        while index < len(args) and args[index] not in (";", "+"):
            exec_tokens.append(args[index])
            index += 1
        if index < len(args):
            index += 1
        if not exec_tokens:
            continue
        exec_base, _exec_args, _, _, exec_unparsed = _unwrap_prefixes(list(exec_tokens))
        if exec_unparsed:
            hit = _ask(
                "`find -exec` 中的 `env -S` 变量展开/转义无法静态解析，实际命令无法确认，请确认（§3/§4）。",
                "wrapper.env_split_unparsed",
                "wrapper",
            )
        elif not exec_base:
            continue
        elif exec_base in ("rm", "rmdir", "shred") or "$" in exec_base or "`" in exec_base:
            hit = _ask(
                "`find -delete` / `-exec rm` 会批量删除文件，请确认（§1）。",
                "destructive.find_delete",
                "destructive",
            )
        elif exec_base in SHELL_C_CMDS or exec_base in ("eval", "su"):
            nested = evaluate_command(
                shlex.join(exec_tokens),
                cwd=cwd,
                check_stdin=False,
                report_fix=False,
                tilde_known=tilde_known,
                pending_audits=pending_audits,
                _depth=_depth + 1,
                _ctx=_ctx,
            )
            if nested is None:
                continue
            if nested.decision == "deny":
                return nested
            if nested.decision == "force_ask" and nested.category == "destructive":
                hit = _ask(
                    "`find -delete` / `-exec rm` 会批量删除文件，请确认（§1）。",
                    "destructive.find_delete",
                    "destructive",
                )
            else:
                hit = nested
        else:
            continue
        if best is None:
            best = hit
    return best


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
        if any(
            a in ("-T", "--timeout")
            or a.startswith("--timeout=")
            or (a.startswith("-T") and a[2:].isdigit())
            for a in args
        ):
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
        if any(
            a in ("-w", "-G")
            or (a.startswith("-w") and a[2:].isdigit())
            or (a.startswith("-G") and a[2:].isdigit())
            for a in args
        ):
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


def _double_bracket_end(text: str, start: int) -> int:
    """Return the offset after the quote-aware `]]` closing a `[[ ... ]]` test expression."""
    index = start + 2
    length = len(text)
    while index < length:
        ch = text[index]
        if ch == "\\":
            index = min(index + 2, length)
            continue
        if text.startswith("$'", index):
            index = _scan_ansi_c_quote_end(text, index + 2)
            continue
        if ch == "'":
            end = text.find("'", index + 1)
            index = length if end < 0 else end + 1
            continue
        if ch == '"':
            index += 1
            while index < length and text[index] != '"':
                if text[index] == "\\":
                    index = min(index + 2, length)
                    continue
                if text.startswith("$(", index):
                    index, _ = _scan_balanced(text, index + 2, "(", ")")
                    continue
                if text[index] == "`":
                    end_bt, closed_bt = _scan_backtick_end(text, index + 1)
                    index = end_bt if closed_bt else index + 1
                    continue
                index += 1
            index = min(index + 1, length)
            continue
        if text.startswith("]]", index):
            before = index == 0 or text[index - 1].isspace() or text[index - 1] in ";|&()<>"
            after = index + 2
            after_ok = (
                after >= length
                or text[after].isspace()
                or text[after] in ";|&()<>#"
            )
            if before and after_ok:
                return after
        index += 1
    return length


def _mask_process_substitutions(text: str) -> str:
    """把 `<(...)` / `>(...)` 压成 `S`，免得它的右括号被当成命令组或 case 标签的闭合。"""
    out: List[str] = []
    index = 0
    length = len(text)
    while index < length:
        ch = text[index]
        if ch in "<>" and text.startswith("(", index + 1):
            end, closed = _scan_balanced(text, index + 2, "(", ")")
            out.append("S")
            index = end if closed else length
            continue
        out.append(ch)
        index += 1
    return "".join(out)


def _test_command_position(prefix: str) -> bool:
    """`[[` 之前是否处于能出现条件表达式的命令位置。

    只有控制前缀（`if`/`while`/`!`/`time -p`…）或命令组/`case` 标签闭合后的命令位置才是；
    `ifwhile` 这类只是以关键字开头的命令名、进程替换 `<(...)` 都不算（`< .env` 在那里是真实重定向）。
    """
    if not prefix or CONTROL_PREFIX_ONLY_RE.fullmatch(prefix):
        return True
    masked = _mask_process_substitutions(_mask_substitutions(_mask_quotes(prefix)))
    masked = re.sub(r"\\.", "  ", masked).rstrip()
    # 掩码后替换/进程替换都已是占位符；剩下以 `)` 结尾且没有语句级分隔符，只可能是
    # 命令组或 case 标签的闭合（同一语句里 `;`/`&&` 之后不会紧跟 `[[`）。
    return masked.endswith(")") and not re.search(r"[;&]", masked)


def _env_redirect_target(text: str) -> Optional[str]:
    """返回引号外首个读取 `.env*` 的输入重定向目标；heredoc/fd 复制不算，`<>` 按读取处理。"""
    index = 0
    length = len(text)
    while index < length:
        ch = text[index]
        if ch == "\\" and index + 1 < length:
            index += 2
            continue
        if text.startswith("$'", index):
            index = _scan_ansi_c_quote_end(text, index + 2)
            continue
        if ch == "'":
            end = text.find("'", index + 1)
            index = length if end < 0 else end + 1
            continue
        if ch == '"':
            index += 1
            while index < length and text[index] != '"':
                if text[index] == "\\":
                    index = min(index + 2, length)
                    continue
                if text.startswith("$(", index):
                    index, _ = _scan_balanced(text, index + 2, "(", ")")
                    continue
                if text[index] == "`":
                    end_bt, closed_bt = _scan_backtick_end(text, index + 1)
                    index = end_bt if closed_bt else index + 1
                    continue
                index += 1
            index = min(index + 1, length)
            continue
        if text.startswith("$(", index) or (
            ch in "<>" and text.startswith("(", index + 1)
        ):
            index, _ = _scan_balanced(text, index + 2, "(", ")")
            continue
        if ch == "`":
            end_bt, closed_bt = _scan_backtick_end(text, index + 1)
            index = end_bt if closed_bt else index + 1
            continue
        prefix = text[:index].strip()
        if text.startswith("[[", index) and _test_command_position(prefix):
            index = _double_bracket_end(text, index)
            continue
        if ch == "<":
            j = index + 1
            if j < length and text[j] == "<":
                while j < length and text[j] == "<":
                    j += 1
                index = j
                continue
            if j < length and text[j] == "&":
                index = j + 1
                continue
            if j < length and text[j] == ">":
                j += 1
            while j < length and text[j].isspace():
                j += 1
            chars: List[str] = []
            while j < length:
                c = text[j]
                if c.isspace() or c in ";|&<>()":
                    break
                dollar_quote = False
                if c == "$" and j + 1 < length and text[j + 1] in "'\"":
                    dollar_quote = True
                    j += 1
                    c = text[j]
                if c in "'\"":
                    quote = c
                    j += 1
                    while j < length and text[j] != quote:
                        if (quote == '"' or dollar_quote) and text[j] == "\\" and j + 1 < length:
                            nxt = text[j + 1]
                            if nxt in "\r\n":
                                j += 2
                                if nxt == "\r" and j < length and text[j] == "\n":
                                    j += 1
                                continue
                            if dollar_quote and quote == "'":
                                if nxt == "x" and j + 3 < length:
                                    hex_digits = text[j + 2 : j + 4]
                                    if re.fullmatch(r"[0-9A-Fa-f]{2}", hex_digits):
                                        chars.append(chr(int(hex_digits, 16)))
                                        j += 4
                                        continue
                                if nxt in "01234567":
                                    end_octal = j + 1
                                    while (
                                        end_octal < length
                                        and end_octal < j + 4
                                        and text[end_octal] in "01234567"
                                    ):
                                        end_octal += 1
                                    chars.append(chr(int(text[j + 1 : end_octal], 8)))
                                    j = end_octal
                                    continue
                                if nxt in "uU":
                                    width = 4 if nxt == "u" else 8
                                    digits = text[j + 2 : j + 2 + width]
                                    if len(digits) == width and re.fullmatch(
                                        r"[0-9A-Fa-f]+", digits
                                    ):
                                        chars.append(chr(int(digits, 16)))
                                        j += 2 + width
                                        continue
                                simple = {
                                    "a": "\a",
                                    "b": "\b",
                                    "e": "\x1b",
                                    "f": "\f",
                                    "n": "\n",
                                    "r": "\r",
                                    "t": "\t",
                                    "v": "\v",
                                    "\\": "\\",
                                    "'": "'",
                                    '"': '"',
                                    "?": "?",
                                }
                                if nxt in simple:
                                    chars.append(simple[nxt])
                                    j += 2
                                    continue
                            chars.append(nxt)
                            j += 2
                            continue
                        chars.append(text[j])
                        j += 1
                    if j < length:
                        j += 1
                    continue
                if c == "\\" and j + 1 < length:
                    nxt = text[j + 1]
                    if nxt in "\r\n":
                        j += 2
                        if nxt == "\r" and j < length and text[j] == "\n":
                            j += 1
                        continue
                    chars.append(nxt)
                    j += 2
                    continue
                chars.append(c)
                j += 1
            target = "".join(chars)
            if target and ENV_FILE_RE.search(target):
                return target
            index = j if j > index else index + 1
            continue
        index += 1
    return None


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
            flag = tokens.pop(0)
            if flag == "--":
                break
            option = flag.split("=", 1)[0]
            if option in (
                "--help",
                "--version",
                "--help-env",
                "--help-xoptions",
                "--help-all",
            ):
                return False
            if option == "--check-hash-based-pycs" and "=" not in flag and tokens:
                tokens.pop(0)
                continue
            if flag.startswith("--"):
                if "=" in flag:
                    continue
                # 未知取值型长选项可能消费下一个非选项参数；保守跳过它，
                # 但若下一个就是 ledger.py extend，则直接识别为脚本调用。
                if tokens and not tokens[0].startswith("-"):
                    if (
                        os.path.basename(tokens[0]) == LEDGER_SCRIPT_NAME
                        and len(tokens) > 1
                        and tokens[1] == "extend"
                    ):
                        return True
                    tokens.pop(0)
                continue
            if flag == "-":
                continue
            pos = 0
            flags = flag[1:]
            stop_options = False
            while pos < len(flags):
                ch = flags[pos]
                if ch in "hV":
                    return False
                if ch == "m":
                    rest = flags[pos + 1 :]
                    if rest:
                        module = rest
                    elif tokens:
                        module = tokens.pop(0)
                    else:
                        return False
                    return (
                        module.split(".")[-1] == "ledger"
                        and bool(tokens)
                        and tokens[0] == "extend"
                    )
                if ch in "XWQ":
                    if not flags[pos + 1 :] and tokens:
                        tokens.pop(0)
                    break
                if ch == "c":
                    stop_options = True
                    break
                pos += 1
            if stop_options:
                break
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
        SENSITIVE_DIR_RE.search(arg)
        or CREDENTIAL_DIR_LITERAL_RE.search(arg)
        or INLINE_ENV_LITERAL_RE.search(arg)
        for arg in args
    )


def _shell_c_scripts(args: List[str], *, su: bool = False, fish: bool = False) -> List[str]:
    """Extract getopt-style `-c` command strings without confusing long options or option values.

    `fish=True` additionally recognizes fish's `--command`/`--command=` forms.
    """
    scripts: List[str] = []
    value_options = {"s"} if su else {"o", "O"}
    index = 0
    while index < len(args):
        arg = args[index]
        index += 1
        if arg == "--":
            break
        if arg.startswith("--"):
            if (su or fish) and arg == "--command":
                if index < len(args):
                    scripts.append(args[index])
                    index += 1
            elif (su or fish) and arg.startswith("--command="):
                scripts.append(arg.split("=", 1)[1])
            elif not su and arg in {"--rcfile", "--init-file"} and index < len(args):
                index += 1
            continue
        if not arg.startswith("-") or arg == "-":
            if not su:
                break
            continue
        flags = arg[1:]
        pos = 0
        while pos < len(flags):
            ch = flags[pos]
            if ch == "c":
                rest = flags[pos + 1 :]
                if rest:
                    scripts.append(rest)
                elif index < len(args):
                    script = args[index]
                    index += 1
                    if script == "--" and index < len(args):
                        script = args[index]
                        index += 1
                    scripts.append(script)
                break
            if ch in value_options:
                if not flags[pos + 1 :] and index < len(args):
                    index += 1
                break
            pos += 1
        if scripts and not su:
            break
    return scripts


def evaluate_command(
    cmd: str,
    cwd: str,
    check_stdin: bool = True,
    report_fix: bool = True,
    tilde_known: bool = True,
    pending_audits: Optional[List[Tuple[Decision, str, str]]] = None,
    _depth: int = 0,
    _ctx: Optional[_EvalContext] = None,
) -> Optional[Decision]:
    """Evaluate a shell command; returns a Decision (deny | force_ask) or None.

    `check_stdin=False` is used for commands whose stdin is the shell's own (command substitution),
    where the outer `</dev/null` does not apply; only deny / force_ask rules are enforced there.
    `report_fix=False` 用于递归进来的内层片段（子 shell、`sh -c`、`$(...)`）：那里拼出的修复命令只是
    内层片段，拿它替换整条命令会丢掉外层包装（`bash -c '…'`、`echo $(…)`），因此不附 `fixed_command`。
    `tilde_known=False` 表示外层已改写 HOME 或换用户执行，`~` 不再静态展开，递归片段继承该标记。
    `pending_audits` 收集 `confirm_exempt` 的审计记录；由 evaluate_payload 在最终允许执行时统一落盘。
    `_depth` 限制嵌套评估深度（超过 `MAX_EVAL_DEPTH` fail-closed）；`_ctx` 在一次请求的递归间共享
    6s 预算与只读缓存。
    """
    _ctx = _ctx or _EvalContext()
    if _depth > MAX_EVAL_DEPTH:
        return _ask(
            "命令嵌套过深无法静态确认，请确认（§3）。", "wrapper.recursion_limit", "wrapper"
        )
    stripped = cmd.strip()
    if not stripped:
        return None
    tilde_known = tilde_known and not _tilde_expansion_shadowed(stripped)

    secret_hit = scan_secrets([stripped], "命令行参数", "secret.command", "secret")
    if secret_hit:
        return secret_hit

    body_stripped, unquoted_heredoc_bodies, kept_line_starts = _strip_heredoc_bodies(stripped)
    statements = _split_outside_quotes(body_stripped, ("&&", "||", "&", ";", "\n"))
    compound_structure = _compound_structure(statements)
    in_case_at = compound_structure[3]
    statement_spans: List[Tuple[int, int]] = []
    _body_pos = 0
    for _stmt in statements:
        _body_start = body_stripped.find(_stmt, _body_pos)
        if _body_start < 0:
            _body_start = _body_pos
        statement_spans.append((_body_start, _body_start + len(_stmt)))
        _body_pos = _body_start + len(_stmt)
    branch_before = [False] * len(statements)
    _prev_nonempty = None
    for _i, _stmt in enumerate(statements):
        if not _strip_comments(_stmt).strip():
            continue
        if _prev_nonempty is not None:
            _gap = body_stripped[
                statement_spans[_prev_nonempty][1] : statement_spans[_i][0]
            ]
            branch_before[_i] = bool(re.search(r";;|;&", _strip_comments(_gap)))
        _prev_nonempty = _i

    # 各语句在原文中的起点：豁免不成立时用它拼出「只改这一处的完整命令」。
    # 无 heredoc 时 body_stripped 与原文等长，直接在它上面定位；有 heredoc 时按保留行映射回原文，
    # 不复用正文里的同名文本（那会把 </dev/null 插进正文，而不是真正要修的语句）。
    fix_base = body_stripped if body_stripped == stripped else stripped
    offsets: List[int] = []
    _pos = 0
    if body_stripped == stripped:
        for stmt in statements:
            _start = fix_base.find(stmt, _pos)
            offsets.append(_start)
            if _start >= 0:
                _pos = _start + len(stmt)
    else:
        out_line_starts: List[int] = []
        _out_pos = 0
        for _line in body_stripped.split("\n"):
            out_line_starts.append(_out_pos)
            _out_pos += len(_line) + 1
        _pos = 0
        for stmt in statements:
            _out_start = body_stripped.find(stmt, _pos)
            if _out_start < 0:
                offsets.append(-1)
                continue
            line_index = bisect_right(out_line_starts, _out_start) - 1
            _start = kept_line_starts[line_index] + (
                _out_start - out_line_starts[line_index]
            )
            if fix_base[_start : _start + len(stmt)] != stmt:
                _start = -1
            offsets.append(_start)
            _pos = _out_start + len(stmt)

    best: Optional[Decision] = None
    # `stdin.pipe_truncated` 是写法错误（直接 deny，可附整条 fixed_command），但仍走低优先级通道：
    # 命中真安全/破坏性确认时只追加提示，不抢规则身份。
    weak: Optional[Decision] = None

    def merge_weak(decision: Optional[Decision]) -> Optional[Decision]:
        """统一在最终判定上保留弱提示，避免 early return 丢掉 pipe 截断修复建议。"""
        if decision is None or weak is None or "管道非首段" in decision.reason:
            return decision
        return decision._replace(reason=f"{decision.reason} 另：{weak.reason}")

    def record(decision: Optional[Decision]) -> None:
        nonlocal best, weak
        if decision is None:
            return
        if decision.rule_id == "stdin.pipe_truncated":
            if weak is None:
                weak = decision
            return
        decision = _apply_confirm_exempt(
            decision, stripped, cwd, pending_audits, ctx=_ctx
        )
        if decision is None:
            return
        if decision.decision == "deny" or best is None:
            best = decision
        elif (
            best.decision == "force_ask"
            and decision.decision == "force_ask"
            and best.category == "wrapper"
            and decision.category != "wrapper"
        ):
            # 具体操作（rm/git/credential/network）优先于泛化 wrapper 提示，避免
            # 动态命令词抢走真正应告知用户的规则身份。
            best = decision

    def scan_group_fragment(fragment: str) -> bool:
        """Scan a group's head/tail for executed substitutions and literal sensitive paths."""
        audit_start = len(pending_audits) if pending_audits is not None else 0
        probe = _strip_single_quotes(fragment)
        for sub in _iter_substitutions(probe) + _iter_process_substitutions(probe):
            if _ctx.remaining() <= 0:
                record(
                    _ask(
                        "命令静态检查超出时间预算（6s），无法完成扫描，请确认（fail-closed）。",
                        "hook.budget_exceeded",
                        "hook",
                    )
                )
                return False
            record(
                evaluate_command(
                    sub,
                    cwd=cwd,
                    check_stdin=False,
                    report_fix=False,
                    tilde_known=tilde_known,
                    pending_audits=pending_audits,
                    _depth=_depth + 1,
                    _ctx=_ctx,
                )
            )
            if best is not None and best.decision == "deny":
                return False

        # An executed substitution may itself contain the sensitive path; its recursive
        # evaluation already recorded it. Avoid logging the same exempted path twice.
        already_logged = pending_audits is not None and any(
            item[0].rule_id == "credential.dir"
            for item in pending_audits[audit_start:]
        )
        if not already_logged and _has_credential_path(
            fragment, cwd=cwd, tilde_known=tilde_known
        ):
            record(
                _ask(
                    "命令涉及敏感凭据目录（如 `.ssh`/`.aws`/`.gnupg`），须由用户明确授权（§3）。",
                    "credential.dir",
                    "credential",
                )
            )
        return True

    # 未加引号定界符的 heredoc 正文仍是数据，只有其中的替换会被执行。
    for heredoc_body in unquoted_heredoc_bodies:
        for inner in _iter_substitutions(heredoc_body):
            if _ctx.remaining() <= 0:
                record(
                    _ask(
                        "命令静态检查超出时间预算（6s），无法完成扫描，请确认（fail-closed）。",
                        "hook.budget_exceeded",
                        "hook",
                    )
                )
                return merge_weak(best)
            record(
                evaluate_command(
                    inner,
                    cwd=cwd,
                    check_stdin=False,
                    report_fix=False,
                    tilde_known=tilde_known,
                    pending_audits=pending_audits,
                    _depth=_depth + 1,
                    _ctx=_ctx,
                )
            )
            if best is not None and best.decision == "deny":
                return merge_weak(best)

    def rewrite_parse_fixed(
        stmt: str,
        stmt_no_comments: str,
        parse_stmt: str,
        parse_start: int,
        fixed_parse: str,
    ) -> str:
        if not fixed_parse:
            return ""
        if parse_stmt == stmt:
            return fixed_parse
        if _strip_comments(stmt) != stmt:
            return ""
        base = stmt.find(stmt_no_comments)
        if base < 0:
            return ""
        start = base + parse_start
        if stmt[start : start + len(parse_stmt)] != parse_stmt:
            return ""
        return stmt[:start] + fixed_parse + stmt[start + len(parse_stmt) :]

    def record_fragment(fragment: str) -> bool:
        if not fragment:
            return True
        redirect_env = _env_redirect_target(fragment)
        if redirect_env:
            record(
                _ask(
                    f"读取环境变量文件 `{redirect_env}` 可能暴露凭据，请确认（§4）。",
                    "credential.env_file",
                    "credential",
                )
            )
        return scan_group_fragment(fragment)

    pending_case_pattern = False
    pending_pattern_prefix = ""
    _token_cache: dict = {}

    def segment_tokens(seg: str) -> List[str]:
        """同一段命令只分词一次（重定向标签预检与主检查共用）；调用方需自行复制再解包。"""
        cached = _token_cache.get(seg)
        if cached is None:
            cached = _tokenize(seg)
            _token_cache[seg] = cached
        return cached

    for stmt_idx, stmt in enumerate(statements):
        if _ctx.remaining() <= 0:
            return merge_weak(
                _deny(
                    "命令静态检查超出时间预算（6s），已阻断（fail-closed）。",
                    "hook.budget_exceeded",
                    "hook",
                )
            )
        stmt_no_comments = _strip_comments(stmt).strip()
        if not stmt_no_comments:
            continue

        pending_at_start = pending_case_pattern
        in_case = in_case_at.get(stmt_idx, False)
        expect_pattern = in_case and (
            pending_at_start or branch_before[stmt_idx] or bool(pending_pattern_prefix)
        )
        parse_stmt = stmt_no_comments
        parse_start = 0
        if pending_pattern_prefix:
            candidate = pending_pattern_prefix + " " + parse_stmt
            part = _strip_case_label_prefix(candidate, leading_paren=True)
            if part is None:
                if not record_fragment(stmt_no_comments):
                    return merge_weak(best)
                pending_pattern_prefix = candidate
                pending_case_pattern = True
                continue
            _prefix, rest = part
            parse_start = len(parse_stmt) - len(rest)
            parse_stmt = rest.lstrip()
            parse_start += len(rest) - len(parse_stmt)
            pending_pattern_prefix = ""
            pending_case_pattern = False
        elif expect_pattern and not _CASE_HEADER_RE.match(parse_stmt):
            part = _strip_case_label_prefix(parse_stmt, leading_paren=True)
            if part is None:
                if not record_fragment(stmt_no_comments):
                    return merge_weak(best)
                pending_pattern_prefix = parse_stmt
                pending_case_pattern = True
                continue
            prefix, rest = part
            parse_start = len(prefix)
            parse_stmt = rest.lstrip()
            parse_start += len(rest) - len(parse_stmt)
            pending_case_pattern = False
        while parse_stmt:
            starts_case = _CASE_HEADER_RE.match(parse_stmt) is not None
            if not starts_case:
                break
            part = _strip_case_label_prefix(parse_stmt, leading_paren=True)
            if part is None:
                pending_case_pattern = True
                break
            prefix, rest = part
            parse_start += len(prefix)
            parse_stmt = rest.lstrip()
            parse_start += len(rest) - len(parse_stmt)
            pending_case_pattern = False

        removed = stmt_no_comments[:parse_start]
        if removed and not record_fragment(removed):
            return merge_weak(best)

        compound_stdin_exempt = _compound_provides_stdin(
            statements, stmt_idx, compound_structure
        )

        # 注释不是语法：先剥注释再按管道切，避免注释里的 `|` / `</dev/null` 被当成命令段。
        pipe_segments = _split_outside_quotes(parse_stmt, ("|",))

        # `</dev/null` 落在管道非首段的输入型命令上，等于把上一段输出丢掉并读到 EOF。
        for seg_idx, seg in enumerate(pipe_segments):
            if _ctx.remaining() <= 0:
                return merge_weak(
                    _deny(
                        "命令静态检查超出时间预算（6s），已阻断（fail-closed）。",
                        "hook.budget_exceeded",
                        "hook",
                    )
                )
            if seg_idx == 0:
                continue
            label = _pipe_redirect_label(seg, segment_tokens(seg))
            if label:
                fixed_stmt = rewrite_parse_fixed(
                    stmt,
                    stmt_no_comments,
                    parse_stmt,
                    parse_start,
                    _drop_late_stage_redirect(parse_stmt),
                )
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
            if _ctx.remaining() <= 0:
                return merge_weak(
                    _deny(
                        "命令静态检查超出时间预算（6s），已阻断（fail-closed）。",
                        "hook.budget_exceeded",
                        "hook",
                    )
                )
            redirect_env = _env_redirect_target(seg)
            if redirect_env:
                record(
                    _ask(
                        f"读取环境变量文件 `{redirect_env}` 可能暴露凭据，请确认（§4）。",
                        "credential.env_file",
                        "credential",
                    )
                )
            group = _split_group(seg)
            if group is not None:
                head, inner, tail = group
                # 组起点之前（case 主语等）和组外壳之后的重定向/替换仍会执行；head 内的文本
                # 不作为命令本身检查，只检查已执行的替换与敏感凭据路径。
                if not scan_group_fragment(head) or not scan_group_fragment(tail):
                    return merge_weak(best)

                tail_has_stdin = bool(
                    STDIN_REDIRECTION_RE.search(_mask_substitutions(_mask_quotes(tail)))
                )
                group_condition = (
                    re.search(r"(?:^|[\s)])(?:if|while|until)\s*!?\s*$", head) is not None
                )
                # 条件位命令的 stdin 来自复合命令本身：简单单命令条件沿用基线豁免；
                # 复合条件（`true && read ...`）只在它所属或外层复合命令的收尾重定向了 stdin 时豁免。
                condition_stdin_exempt = group_condition and (
                    not re.search(r"&&|\|\||;", inner)
                    or compound_stdin_exempt
                )
                record(
                    evaluate_command(
                        inner,
                        cwd=cwd,
                        check_stdin=(
                            check_stdin
                            and seg_idx == 0
                            and not tail_has_stdin
                            and not condition_stdin_exempt
                            and not compound_stdin_exempt
                        ),
                        report_fix=False,
                        tilde_known=tilde_known,
                        pending_audits=pending_audits,
                        _depth=_depth + 1,
                        _ctx=_ctx,
                    )
                )
                if best is not None and best.decision == "deny":
                    return merge_weak(best)
                continue

            # Hidden commands: `$(...)`、反引号与进程替换先于外层命令执行。
            probe = _strip_single_quotes(seg)
            for inner in _iter_substitutions(probe) + _iter_process_substitutions(probe):
                record(
                    evaluate_command(
                        inner,
                        cwd=cwd,
                        check_stdin=False,
                        report_fix=False,
                        tilde_known=tilde_known,
                        pending_audits=pending_audits,
                        _depth=_depth + 1,
                        _ctx=_ctx,
                    )
                )
                if best is not None and best.decision == "deny":
                    return merge_weak(best)

            # 数组赋值 `name=( ... )` 的内容是数据不是命令：只去掉数组内容，其余（赋值名、尾部
            # 命令/重定向）仍按常规规则检查，不把数组元素当命令递归。
            remainder = _array_assignment_remainder(seg)
            if remainder is not None:
                record(
                    evaluate_command(
                        remainder,
                        cwd=cwd,
                        check_stdin=check_stdin and seg_idx == 0,
                        report_fix=False,
                        tilde_known=tilde_known,
                        pending_audits=pending_audits,
                        _depth=_depth + 1,
                        _ctx=_ctx,
                    )
                )
                if best is not None and best.decision == "deny":
                    return merge_weak(best)
                continue

            tokens = list(segment_tokens(seg))
            head_token = tokens[0].lstrip("({!") if tokens else ""
            condition_stmt = any(
                head_token == keyword or head_token.startswith(keyword + "(")
                for keyword in ("if", "while", "until")
            ) or any(
                # `then while read x` / `do while read x`：语句开头的控制关键字里含条件头，
                # 首个命令词仍属条件位，读的是所在复合命令的 stdin。
                re.match(r"^(?:if|while|until)(?=$|[\s(;&|])", word)
                for word in _leading_compound_keywords(seg)
            )
            base, args, has_timeout, env_dump, env_unparsed = _unwrap_prefixes(tokens)
            if env_unparsed:
                record(
                    _ask(
                        "`env -S` 的变量展开/转义无法静态解析，实际命令无法确认，请确认（§3/§4）。",
                        "wrapper.env_split_unparsed",
                        "wrapper",
                    )
                )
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
            # 命令词本身来自变量/命令替换时无法静态确认实际执行什么；fail-closed 交给用户确认。
            if "$" in base or "`" in base:
                record(
                    _ask(
                        "命令词含变量展开或命令替换，实际执行的命令无法静态确认，请确认（§3）。",
                        "wrapper.dynamic_command",
                        "wrapper",
                    )
                )

            # Recursively check `sh -c` / `bash -lc` / `zsh -ec` / `fish -c` inner script.
            if base in SHELL_C_CMDS:
                for script in _shell_c_scripts(args, fish=(base == "fish")):
                    record(
                        evaluate_command(
                            script,
                            cwd=cwd,
                            check_stdin=check_stdin and not seg_has_stdin and seg_idx == 0,
                            report_fix=False,
                            tilde_known=tilde_known and not QUOTED_TILDE_RE.search(seg),
                            pending_audits=pending_audits,
                            _depth=_depth + 1,
                            _ctx=_ctx,
                        )
                    )
                    if best is not None and best.decision == "deny":
                        return merge_weak(best)

            if base == "eval":
                eval_args = list(args)
                while eval_args and eval_args[0] == "--":
                    eval_args.pop(0)
                # shell 的 `eval` 把参数按空格拼回一个字符串再重新解析（不是 argv 直传）。
                record(
                    evaluate_command(
                        " ".join(eval_args),
                        cwd=cwd,
                        check_stdin=check_stdin and not seg_has_stdin and seg_idx == 0,
                        report_fix=False,
                        tilde_known=tilde_known and not QUOTED_TILDE_RE.search(seg),
                        pending_audits=pending_audits,
                        _depth=_depth + 1,
                        _ctx=_ctx,
                    )
                )
                if best is not None and best.decision == "deny":
                    return merge_weak(best)
                if best is None and any("$" in a or "`" in a for a in eval_args):
                    record(
                        _ask(
                            "`eval` 参数含变量展开或命令替换，实际命令无法静态确认，请确认（§3）。",
                            "wrapper.dynamic_command",
                            "wrapper",
                        )
                    )

            if base == "su":
                for script in _shell_c_scripts(args, su=True):
                    record(
                        evaluate_command(
                            script,
                            cwd=cwd,
                            check_stdin=check_stdin and not seg_has_stdin and seg_idx == 0,
                            report_fix=False,
                            tilde_known=False,
                            pending_audits=pending_audits,
                            _depth=_depth + 1,
                            _ctx=_ctx,
                        )
                    )
                    if best is not None and best.decision == "deny":
                        return merge_weak(best)

            if base in INTERACTIVE_CMDS:
                return merge_weak(
                    _deny(
                        f"禁止执行可能阻塞的交互式命令 `{base}`。请改用非交互替代命令。",
                        "interactive.blocked",
                        "interactive",
                    )
                )

            if base == "top" and not any(a == "-l" or a.startswith("-l") for a in args):
                return merge_weak(
                    _deny(
                        "禁止无批处理参数执行交互式 `top`（请用 `top -l 1`）。",
                        "interactive.top",
                        "interactive",
                    )
                )

            timeout_err = _check_network_timeout(base, args, has_timeout)
            if timeout_err:
                return merge_weak(timeout_err)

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
            if (
                check_stdin
                and seg_idx == 0
                and base not in NO_STDIN_CMDS
                and not condition_stmt
                and not compound_stdin_exempt
            ):
                if not seg_has_stdin and _needs_stdin_closure(base, args, cwd):
                    start = offsets[stmt_idx] if report_fix else -1
                    head_fix = (
                        rewrite_parse_fixed(
                            stmt,
                            stmt_no_comments,
                            parse_stmt,
                            parse_start,
                            _close_head_stage(parse_stmt),
                        )
                        if start >= 0
                        else ""
                    )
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
            seg_tilde_known = tilde_known and not QUOTED_TILDE_RE.search(seg)
            if (
                _has_credential_path(seg, cwd=cwd, tilde_known=seg_tilde_known)
                and not key_command
            ):
                record(
                    _ask(
                        "命令涉及敏感凭据目录（如 `.ssh`/`.aws`/`.gnupg`），须由用户明确授权（§3）。",
                        "credential.dir",
                        "credential",
                    )
                )

            if base == "git":
                record(_check_git_action(args, cwd, ctx=_ctx))
                if best is not None and best.decision == "deny":
                    return merge_weak(best)

            if base == "rm":
                record(
                    _check_rm_force(args, cwd, seg_tilde_known, ctx=_ctx)
                )

            if base == "find":
                record(
                    _check_find_delete(
                        args,
                        cwd,
                        tilde_known=tilde_known,
                        pending_audits=pending_audits,
                        _depth=_depth,
                        _ctx=_ctx,
                    )
                )

            record(_check_release_action(base, args))

            # Track `cd <dir>` within the same statement chain for later `git commit`.
            if base == "cd" and args and not args[0].startswith("-"):
                cwd = os.path.join(cwd, args[0]) if not os.path.isabs(args[0]) else args[0]

    if best is None:
        return weak
    # 不抢规则身份，但把写法错误一并提示，避免确认完仍是空结果。
    return merge_weak(best)


WRITE_TOOL_NAMES = {
    "write_file",
    "edit_file",
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
    "write",
    "edit",
}
COMMAND_TOOL_NAMES = {
    "run_command",
    "bash",
    "sh",
    "shell",
    "execute_command",
    "exec_command",
    "terminal",
    "command",
    "run_shell_command",
}
NON_COMMAND_TOOL_NAMES = {
    "read_file",
    "view_file",
    "view_file_outline",
    "view_code_item",
    "list_dir",
    "find_by_name",
    "grep_search",
    "glob",
    "grep",
    "ls",
    "read",
    "search_web",
    "web_search",
    "command_status",
    "ask_question",
    "update_steps",
}
WRITE_CONTENT_KEYS = ("Content", "ReplacementContent", "Replacement", "CodeContent", "content", "newText")
WRITE_CHUNK_KEYS = ("ReplacementChunks", "edits", "Edits", "chunks")
WRITE_CHUNK_TEXT_KEYS = ("ReplacementContent", "newText", "Replacement", "Content", "content")


def _extract_write_texts(payload: dict) -> Tuple[Optional[str], List[str], bool]:
    """Extract (target_path, texts, has_content_field) from common write/edit payload shapes."""
    args = payload.get("toolCall", {}).get("args") if isinstance(payload.get("toolCall"), dict) else None
    if not isinstance(args, dict):
        args = payload.get("input") if isinstance(payload.get("input"), dict) else None
    if not isinstance(args, dict):
        args = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    if not isinstance(args, dict):
        args = {}

    path: Optional[str] = None
    for key in ("Path", "TargetFile", "path", "file_path", "target_file"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            path = val
            break
    texts: List[str] = []
    has_content_field = False
    for key in WRITE_CONTENT_KEYS:
        val = args.get(key)
        if isinstance(val, str):
            has_content_field = True
            texts.append(val)
    for list_key in WRITE_CHUNK_KEYS:
        chunks = args.get(list_key)
        if isinstance(chunks, list):
            for item in chunks:
                if isinstance(item, dict):
                    for sub_key in WRITE_CHUNK_TEXT_KEYS:
                        val = item.get(sub_key)
                        if isinstance(val, str):
                            has_content_field = True
                            texts.append(val)
    return path, texts, has_content_field


def _extract_command(payload: dict) -> Optional[str]:
    tool_call = payload.get("toolCall")
    if isinstance(tool_call, dict):
        args = tool_call.get("args")
        if isinstance(args, dict):
            for key in ("CommandLine", "command"):
                val = args.get(key)
                if isinstance(val, str):
                    return val
    tool_input = payload.get("tool_input")
    if isinstance(tool_input, dict) and isinstance(tool_input.get("command"), str):
        return tool_input["command"]
    inp = payload.get("input")
    if isinstance(inp, dict) and isinstance(inp.get("command"), str):
        return inp["command"]
    if isinstance(payload.get("command"), str):
        return payload["command"]
    return None


def _evaluate_command_with_audits(cmd: str, cwd: str, ctx: _EvalContext) -> Optional[Decision]:
    pending_audits: List[Tuple[Decision, str, str]] = []
    decision = evaluate_command(cmd, cwd=cwd, pending_audits=pending_audits, _ctx=ctx)
    if decision is None:
        _flush_exempt_audits(pending_audits)
    return decision


def evaluate_payload(
    payload: dict, _ctx: Optional[_EvalContext] = None
) -> Optional[Decision]:
    """按工具名四分（写类/命令类/已知只读/缺失或未知）并 fail-closed 处理畸形载荷。"""
    _ctx = _ctx or _EvalContext()
    tool_call = payload.get("toolCall")
    tool_call = tool_call if isinstance(tool_call, dict) else {}
    tool_name = str(tool_call.get("name") or payload.get("toolName") or "").lower()
    cwd = str(payload.get("cwd") or os.getcwd())

    if tool_name in WRITE_TOOL_NAMES:
        path, texts, has_content_field = _extract_write_texts(payload)
        if path is None and not has_content_field:
            return _deny(
                f"写入工具 `{tool_name}` 缺少路径与内容字段（fail-closed）。",
                "hook.invalid_payload",
                "hook",
            )
        hit = scan_secrets(
            texts,
            f"写入内容（{os.path.basename(path) if path else tool_name}）",
            "secret.write_content",
            "secret",
        )
        if hit:
            return hit
        if path is not None:
            if _has_credential_path(path, cwd=cwd):
                return _apply_confirm_exempt(
                    _ask(
                        "写入涉及敏感凭据目录（如 `.ssh`/`.aws`/`.gnupg`），须由用户明确授权（§3）。",
                        "credential.dir",
                        "credential",
                    ),
                    f"write {path}",
                    cwd,
                    ctx=_ctx,
                )
            env_target = bool(ENV_FILE_RE.search(path))
            if not env_target:
                resolved = _resolve_path_with_suffix(path, cwd, True)
                env_target = bool(resolved and ENV_FILE_RE.search(resolved))
            if env_target:
                return _apply_confirm_exempt(
                    _ask(
                        "写入环境变量文件可能落入凭据，请确认（§4）。",
                        "credential.env_write",
                        "credential",
                    ),
                    f"write {path}",
                    cwd,
                    ctx=_ctx,
                )
        return None

    if tool_name in COMMAND_TOOL_NAMES:
        cmd = _extract_command(payload)
        if cmd is None or not cmd.strip():
            return _deny(
                f"命令工具 `{tool_name}` 缺少命令或命令为空（fail-closed）。",
                "hook.invalid_payload",
                "hook",
            )
        return _evaluate_command_with_audits(cmd, cwd, _ctx)

    if tool_name in NON_COMMAND_TOOL_NAMES:
        return None

    if not tool_name:
        cmd = _extract_command(payload)
        if cmd is None:
            return _deny(
                "Hook 输入缺少工具名与命令字段（fail-closed）。",
                "hook.invalid_payload",
                "hook",
            )
        if not cmd.strip():
            return _deny(
                "Hook 输入命令为空（fail-closed）。", "hook.invalid_payload", "hook"
            )
        return _evaluate_command_with_audits(cmd, cwd, _ctx)

    cmd = _extract_command(payload)
    if cmd is None:
        return _deny(
            f"未识别的工具 `{tool_name}` 且无命令字段（fail-closed）。",
            "hook.invalid_payload",
            "hook",
        )
    if not cmd.strip():
        return _deny(
            f"未识别的工具 `{tool_name}` 命令为空（fail-closed）。",
            "hook.invalid_payload",
            "hook",
        )
    return _evaluate_command_with_audits(cmd, cwd, _ctx)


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
    parser = argparse.ArgumentParser(description="Non-interactive & safety command check for DSH payloads")
    parser.add_argument("--mode", choices=("json", "exit2"), default="json")
    parser.add_argument("--host", choices=("dsh", "antigravity", "opencode"), default="dsh")
    args = parser.parse_args()

    try:
        raw = sys.stdin.read(MAX_STDIN_BYTES + 1)
        if len(raw) > MAX_STDIN_BYTES:
            return _emit(
                args.mode,
                _deny(
                    f"Hook 输入超过 {MAX_STDIN_BYTES} 字节上限（fail-closed）。",
                    "hook.invalid_payload",
                    "hook",
                ),
            )
        if not raw.strip():
            return _emit(
                args.mode,
                _deny("Hook 输入为空（fail-closed）。", "hook.invalid_payload", "hook"),
            )
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            return _emit(args.mode, _deny("Hook 输入必须是 JSON 对象（fail-closed）。", "hook.invalid_payload", "hook"))
        return _emit(args.mode, evaluate_payload(payload))
    except Exception as exc:
        return _emit(args.mode, _deny(f"Hook 执行异常（fail-closed）：{exc}", "hook.error", "hook"))


if __name__ == "__main__":
    raise SystemExit(main())
