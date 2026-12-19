#!/usr/bin/env python3
"""声明式安装器：部署三宿主（DSH / Antigravity / OpenCode）全局规则、钩子脚本、共享技能与角色代理。

源文件与目标路径全部由 `scripts/sync-manifest.json` 声明；角色代理由
`~/.config/easydev/models.json` 生成，缺省各角色 inherit。支持校验、备份与回滚。
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from datetime import datetime, timezone
from typing import Any

from models import (
    ConfigError,
    MAX_CONFIG_BYTES,
    OPTIONAL_ROLES,
    REQUIRED_ROLES,
    parse_json_text,
    validate_config,
)

MANIFEST = "sync-manifest.json"
PROFILE_MARK = "<!-- PROFILE -->"
GENERATED = (
    "<!-- 生成文件：改 agent-rules/base.md 与 profiles/<profile>.md 后重新运行 "
    "scripts/install.py --compose -->\n"
)
BACKUP_ROOT = "~/.config/agent-rules/.backups"
LOCK_PATH = "~/.config/agent-rules/.install.lock"
SKILL_STATE = ".install-state.json"
MODELS_CONFIG = "~/.config/easydev/models.json"
AGENT_MARKER = "<!-- managed by easy_ai install.py -->"
ANTIGRAVITY_AGENT = "~/.gemini/config/agents/easydev-{role}.md"
OPENCODE_AGENT = "~/.config/opencode/agents/easydev-{role}.md"
HOST_LABELS = {"dsh": "DSH", "antigravity": "Antigravity", "opencode": "OpenCode"}
_ROLE_NAMES = tuple(REQUIRED_ROLES) + tuple(OPTIONAL_ROLES)
_ROLE_DOCS = ("role-dev.md", "role-review.md", "role-design.md")
_ROLE_TITLES = ("开发", "审查", "设计")
_ROLE_DESCRIPTIONS = (
    "EasyDev 开发子代理：按冻结设计与最小完整改动实施",
    "EasyDev 独立审查子代理：按冻结设计审查代码与风险",
    "EasyDev 设计子代理：产出冻结设计与实施计划",
)
_ROLE_TOOLS = (
    "[read_file, edit_file, write_file, run_command, manage_task, search_web]",
    "[read_file, run_command, search_web]",
    "[read_file, run_command, search_web]",
)
if not (
    len(_ROLE_NAMES)
    == len(_ROLE_DOCS)
    == len(_ROLE_TITLES)
    == len(_ROLE_DESCRIPTIONS)
    == len(_ROLE_TOOLS)
):
    raise RuntimeError("ROLE_META 元组长度不一致")
ROLE_META = {
    role: {"doc": doc, "title": title, "description": description, "tools": tools}
    for role, doc, title, description, tools in zip(
        _ROLE_NAMES, _ROLE_DOCS, _ROLE_TITLES, _ROLE_DESCRIPTIONS, _ROLE_TOOLS
    )
}
ROLES = tuple(ROLE_META)


def expand(path: str) -> str:
    return os.path.expanduser(path)


def shorten(path: str) -> str:
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home + os.sep) else path


def _symlink_points_to(path: str, link: str) -> bool:
    """软链是否指向预期目标；相对链接按所在目录解析，同一目标的不同写法视为一致。"""
    if not os.path.islink(path):
        return False
    try:
        current = os.readlink(path)
    except OSError:
        return False
    if current == link:
        return True
    resolved = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(path)), current))
    return resolved == os.path.realpath(link)


def _ensure_dir(path: str) -> None:
    """Create missing directories at 0755 without changing existing user directories."""
    path = os.path.abspath(path or ".")
    missing = []
    probe = path
    while not os.path.exists(probe):
        missing.append(probe)
        parent = os.path.dirname(probe)
        if parent == probe:
            break
        probe = parent
    os.makedirs(path, exist_ok=True)
    for created in reversed(missing):
        os.chmod(created, 0o755)


@contextlib.contextmanager
def _install_lock():
    path = expand(LOCK_PATH)
    fd = None
    try:
        _ensure_dir(os.path.dirname(path))
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        os.fchmod(fd, 0o600)
    except OSError as exc:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        sys.exit(f"Error: 无法准备安装锁 {shorten(path)}：{exc}")
    with os.fdopen(fd, "a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def validate_manifest(data: Any) -> dict:
    """严格校验安装清单结构；任何不符抛 ValueError。"""
    if not isinstance(data, dict) or set(data) != {"version", "rules", "skills"}:
        raise ValueError("清单顶层必须恰为 version/rules/skills")
    if type(data["version"]) is not int or data["version"] != 2:
        raise ValueError("清单 version 必须为整数 2")
    rules = data["rules"]
    if not isinstance(rules, dict) or set(rules) != {"compose", "shared"}:
        raise ValueError("清单 rules 必须恰含 compose/shared")
    compose = rules["compose"]
    if not isinstance(compose, dict) or set(compose) != {"base", "target", "entries"}:
        raise ValueError("清单 rules.compose 必须恰含 base/target/entries")
    for key in ("base", "target"):
        if not isinstance(compose[key], str) or not compose[key]:
            raise ValueError(f"清单 rules.compose.{key} 必须是非空字符串")
    entries = compose["entries"]
    if not isinstance(entries, dict) or not entries:
        raise ValueError("清单 rules.compose.entries 必须是非空对象")
    if not all(
        isinstance(key, str) and key and isinstance(value, str) and value
        for key, value in entries.items()
    ):
        raise ValueError("清单 rules.compose.entries 的键值必须是非空字符串")
    shared = rules["shared"]
    if not isinstance(shared, list):
        raise ValueError("清单 rules.shared 必须是数组")
    for item in shared:
        if not isinstance(item, dict) or set(item) != {"source", "target"}:
            raise ValueError("清单 rules.shared 每项必须恰含 source/target")
        if not all(isinstance(item[key], str) and item[key] for key in ("source", "target")):
            raise ValueError("清单 rules.shared 的 source/target 必须是非空字符串")
    skills = data["skills"]
    if not isinstance(skills, dict) or not skills:
        raise ValueError("清单 skills 必须是非空对象")
    if "easydev" not in skills:
        raise ValueError("清单 skills 必须包含 easydev")
    for name, spec in skills.items():
        if not isinstance(name, str) or not name:
            raise ValueError("清单 skills 的名称必须是非空字符串")
        if not isinstance(spec, dict) or set(spec) != {"source", "include", "target", "links"}:
            raise ValueError(f"清单技能 {name} 必须恰含 source/include/target/links")
        for key in ("source", "target"):
            if not isinstance(spec[key], str) or not spec[key]:
                raise ValueError(f"清单技能 {name}.{key} 必须是非空字符串")
        include = spec["include"]
        if not isinstance(include, list) or not include or not all(
            isinstance(item, str) and item for item in include
        ):
            raise ValueError(f"清单技能 {name}.include 必须是非空字符串数组")
        links = spec["links"]
        if not isinstance(links, list) or not all(
            isinstance(item, str) and item for item in links
        ):
            raise ValueError(f"清单技能 {name}.links 必须是字符串数组")
    return data


def load_manifest(script_dir: str) -> dict:
    path = os.path.join(script_dir, MANIFEST)
    if not os.path.isfile(path):
        sys.exit(f"Error: 缺少安装清单 {path}")
    try:
        with open(path, encoding="utf-8") as handle:
            data = parse_json_text(handle.read())
        return validate_manifest(data)
    except (OSError, UnicodeDecodeError, ConfigError, ValueError) as exc:
        sys.exit(f"Error: {path} 清单无效：{exc}")


def read_source(root: str, relpath: str) -> bytes:
    local = os.path.join(root, relpath)
    if os.path.isfile(local):
        with open(local, "rb") as handle:
            return handle.read()
    sys.exit(f"Error: 源文件不存在：{local}")


def read_text_source(root: str, relpath: str) -> str:
    try:
        return read_source(root, relpath).decode("utf-8")
    except UnicodeDecodeError:
        sys.exit(f"Error: 源文件不是有效 UTF-8：{relpath}")


def compose(base_text: str, profile_text: str) -> bytes:
    if PROFILE_MARK not in base_text:
        sys.exit(f"Error: base 规则缺少 {PROFILE_MARK} 占位符")
    return (GENERATED + base_text.replace(PROFILE_MARK, profile_text.strip())).encode()


def load_models_config() -> dict[str, dict[str, str]]:
    """安全读取可选的用户模型配置；缺省三角色 inherit，任何异常都在写入前退出。"""
    path = expand(MODELS_CONFIG)
    config = {role: {"model": "inherit", "reasoning_effort": "inherit"} for role in ROLES}
    if not os.path.lexists(path):
        return config
    if os.path.islink(path):
        sys.exit(f"Error: 模型配置不能是软链：{shorten(path)}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        return config
    except OSError as exc:
        sys.exit(f"Error: 无法读取模型配置 {shorten(path)}：{exc}")
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            sys.exit(f"Error: 模型配置不是普通文件：{shorten(path)}")
        if info.st_size > MAX_CONFIG_BYTES:
            sys.exit(f"Error: 模型配置超过大小上限：{shorten(path)}")
        with os.fdopen(fd, "rb") as handle:
            fd = -1
            payload = handle.read(MAX_CONFIG_BYTES + 1)
        if len(payload) > MAX_CONFIG_BYTES:
            sys.exit(f"Error: 模型配置超过大小上限：{shorten(path)}")
    except OSError as exc:
        sys.exit(f"Error: 无法读取模型配置 {shorten(path)}：{exc}")
    finally:
        if fd >= 0:
            os.close(fd)
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        sys.exit(f"Error: 模型配置不是有效 UTF-8：{shorten(path)}")
    try:
        data = parse_json_text(text)
        validate_config(data)
    except ConfigError as exc:
        sys.exit(f"Error: 模型配置无效（{shorten(path)}）：{exc}")
    for role in ROLES:
        if role in data:
            config[role] = {
                "model": data[role]["model"],
                "reasoning_effort": data[role]["reasoning_effort"],
            }
    return config


def render_agent(host: str, role: str, settings: dict, reference: str) -> bytes:
    """生成角色代理正文；受管标记用于区分用户自建文件。"""
    model = settings["model"]
    effort = settings["reasoning_effort"]
    lines = ["---"]
    if host == "antigravity":
        mapped = {"antigravity/flash": "flash", "antigravity/pro": "pro"}.get(model, "inherit")
        lines.extend(
            [
                f"name: easydev-{role}",
                f"description: {ROLE_META[role]['description']}",
                "subagent: true",
                "mainAgent: false",
                f"tools: {ROLE_META[role]['tools']}",
                f"model: {mapped}",
            ]
        )
    else:
        lines.extend([f"description: {ROLE_META[role]['description']}", "mode: subagent"])
        if model == "inherit":
            if effort != "inherit":
                lines.append("disabled: true")
        elif not model.startswith("easyagy/"):
            suffix = "" if effort == "inherit" else f"#{effort}"
            lines.append(f"model: {json.dumps(f'{model}{suffix}', ensure_ascii=False)}")
    lines.extend(
        [
            "---",
            "",
            AGENT_MARKER,
            f"只履行 EasyDev {ROLE_META[role]['title']}角色，不重做分流、不派子任务、不重置预算、不宣布完成。",
            f"开始前完整阅读 `{reference}`，严格按其职责与流程履职；材料不足或新风险回报主代理。",
            "",
        ]
    )
    return "\n".join(lines).encode("utf-8")


def build_actions(manifest: dict, component: str, root: str, profile: str) -> list[dict]:
    actions: list[dict] = []
    if component in ("rules", "all"):
        spec = manifest["rules"]["compose"]
        base = read_text_source(root, spec["base"])
        profile_path = f"agent-rules/profiles/{profile}.md"
        profile_text = read_text_source(root, profile_path)
        actions.append(
            {
                "kind": "file",
                "target": expand(spec["target"]),
                "data": compose(base, profile_text),
                "label": f"全局规则（{profile} profile）",
            }
        )
        for item in manifest["rules"].get("shared", []):
            actions.append(
                {
                    "kind": "file",
                    "target": expand(item["target"]),
                    "data": read_source(root, item["source"]),
                    "label": item["source"],
                }
            )
        for host, entry in spec["entries"].items():
            actions.append(
                {
                    "kind": "symlink",
                    "target": expand(entry),
                    "link": expand(spec["target"]),
                    "label": f"{HOST_LABELS.get(host, host)} 规则入口",
                }
            )
    if component in ("skills", "all"):
        for name, spec in manifest["skills"].items():
            actions.append(
                {
                    "kind": "tree",
                    "target": expand(spec["target"]),
                    "source": os.path.join(root, spec["source"]),
                    "include": spec["include"],
                    "label": f"技能 {name}",
                }
            )
            for link in spec.get("links", []):
                actions.append(
                    {
                        "kind": "symlink",
                        "target": expand(link),
                        "link": expand(spec["target"]),
                        "label": f"技能 {name} 入口",
                    }
                )
        config = load_models_config()
        easydev_root = expand(manifest["skills"]["easydev"]["target"])
        for role in ROLES:
            reference = os.path.join(easydev_root, "references", ROLE_META[role]["doc"])
            for host, template in (
                ("antigravity", ANTIGRAVITY_AGENT),
                ("opencode", OPENCODE_AGENT),
            ):
                actions.append(
                    {
                        "kind": "managed_file",
                        "target": expand(template.format(role=role)),
                        "data": render_agent(host, role, config[role], reference),
                        "label": f"{HOST_LABELS[host]} 角色代理 easydev-{role}",
                    }
                )
    return actions


def tree_files(action: dict) -> dict[str, str]:
    """返回 {相对路径: 源文件}；目录递归展开，缺失条目直接失败。"""
    files: dict[str, str] = {}
    for item in action["include"]:
        source = os.path.join(action["source"], item)
        if os.path.isfile(source):
            files[item] = source
        elif os.path.isdir(source):
            for dirpath, dirnames, names in os.walk(source):
                dirnames[:] = [name for name in dirnames if name != "__pycache__"]
                for name in names:
                    if name.endswith(".pyc"):
                        continue
                    full = os.path.join(dirpath, name)
                    files[os.path.relpath(full, action["source"])] = full
        else:
            sys.exit(f"Error: 技能源文件不存在：{source}")
    return files


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def _expected_files(action: dict) -> dict[str, bytes]:
    return {relative: _read_bytes(source) for relative, source in tree_files(action).items()}


def _is_valid_skill_relpath(rel: Any) -> bool:
    if not isinstance(rel, str) or not rel:
        return False
    if "\x00" in rel or "\\" in rel or os.path.isabs(rel) or rel == SKILL_STATE:
        return False
    if os.path.normpath(rel) != rel:
        return False
    return all(part not in ("", ".", "..") for part in rel.split("/"))


def _is_valid_sha256(val: Any) -> bool:
    return isinstance(val, str) and bool(re.fullmatch(r"[0-9a-f]{64}", val))


def _read_skill_state(target: str) -> tuple[str, dict[str, str] | None, str | None]:
    """三态读取技能状态：absent（真无状态）/ valid / invalid（损坏或非法）。"""
    path = os.path.join(target, SKILL_STATE)
    if not os.path.lexists(path):
        return "absent", None, None
    if os.path.islink(path):
        return "invalid", None, f"技能状态文件是符号链接：{path}"
    if not os.path.isfile(path):
        return "invalid", None, f"技能状态文件不是普通文件：{path}"
    try:
        data = parse_json_text(_read_bytes(path).decode("utf-8"))
    except (OSError, UnicodeDecodeError, ConfigError, ValueError, RecursionError) as exc:
        return "invalid", None, f"技能状态文件损坏或无法解析（{exc}）：{path}"
    if not isinstance(data, dict) or not all(
        _is_valid_skill_relpath(key) and _is_valid_sha256(value)
        for key, value in data.items()
    ):
        return "invalid", None, f"技能状态文件包含非法路径或哈希条目：{path}"
    return "valid", data, None


def _validate_tree_ancestors(target: str) -> None:
    """拒绝技能目标祖先中的软链/非目录组件；新目标只要祖先合法即可创建。"""
    home = os.path.abspath(os.path.expanduser("~"))
    target_abs = os.path.abspath(target)
    try:
        in_home = os.path.commonpath([home, target_abs]) == home
    except ValueError:
        in_home = False
    if in_home:
        rel = os.path.relpath(target_abs, home)
        cur = home
        for part in rel.split(os.sep):
            cur = os.path.join(cur, part)
            if os.path.islink(cur):
                raise ValueError(f"技能路径包含符号链接，拒绝写入：{cur}")
            if os.path.exists(cur) and not os.path.isdir(cur):
                raise ValueError(f"技能路径存在非目录组件，拒绝写入：{cur}")
        return
    parent = os.path.dirname(target_abs)
    if os.path.islink(target_abs) or (
        os.path.exists(target_abs) and not os.path.isdir(target_abs)
    ):
        raise ValueError(f"技能路径包含符号链接或非目录组件，拒绝写入：{target_abs}")
    if os.path.islink(parent):
        raise ValueError(f"技能路径包含符号链接，拒绝写入：{parent}")
    if os.path.exists(parent) and not os.path.isdir(parent):
        raise ValueError(f"技能路径存在非目录组件，拒绝写入：{parent}")


def _check_tree_path_contained(target: str, relative: str) -> bool:
    """仅当 relative 的树内中间目录均为真实目录且落在 target 真实路径内时返回 True。"""
    if not _is_valid_skill_relpath(relative):
        return False
    if os.path.islink(target) or not os.path.isdir(target):
        return False
    root_real = os.path.realpath(target)
    parts = relative.split("/")
    cur = target
    for part in parts[:-1]:
        cur = os.path.join(cur, part)
        if os.path.islink(cur):
            return False
        if os.path.exists(cur):
            if not os.path.isdir(cur):
                return False
            cur_real = os.path.realpath(cur)
            if cur_real != root_real and not cur_real.startswith(root_real + os.sep):
                return False
    parent = os.path.dirname(os.path.join(target, relative))
    if os.path.exists(parent):
        if os.path.islink(parent):
            return False
        parent_real = os.path.realpath(parent)
        if parent_real != root_real and not parent_real.startswith(root_real + os.sep):
            return False
    return True


def _check_tree(action: dict) -> bool:
    target = action["target"]
    try:
        _validate_tree_ancestors(target)
    except ValueError:
        return False
    if os.path.islink(target) or not os.path.isdir(target):
        return False
    state_status, prior, _ = _read_skill_state(target)
    if state_status != "valid" or prior is None:
        return False
    expected = _expected_files(action)
    for relative in set(expected) | set(prior):
        if not _check_tree_path_contained(target, relative):
            return False
    for relative, data in expected.items():
        path = os.path.join(target, relative)
        if not os.path.isfile(path) or os.path.islink(path):
            return False
        current = _read_bytes(path)
        if current == data:
            continue
        if relative not in prior:
            return False  # state 已存在但没有托管记录：本地同名冲突，apply 会保留
        if prior.get(relative) == _sha256(current):
            return False  # 已安装旧版且本地未改，apply 会更新
        # 本地已修改：按约定保留，不判为部署不一致
    for relative, recorded in prior.items():
        if relative in expected:
            continue
        path = os.path.join(target, relative)
        if (
            os.path.isfile(path)
            and not os.path.islink(path)
            and _sha256(_read_bytes(path)) == recorded
        ):
            return False  # 上游已移除但本地仍是未改旧文件，apply 会清理
    return True


def _apply_tree(action: dict) -> None:
    """合并安装：覆盖未改旧版与新增文件，保留本地修改与自建文件。"""
    target = action["target"]
    _validate_tree_ancestors(target)
    expected = _expected_files(action)
    migrating = os.path.isdir(target) and bool(os.listdir(target))
    _ensure_dir(target)
    state_status, prior_raw, reason = _read_skill_state(target)
    if state_status == "invalid":
        raise ValueError(reason)
    if state_status == "valid":
        prior = prior_raw or {}
        state_exists = True
    else:
        prior = {}
        state_exists = False
    for relative in set(expected) | set(prior):
        if not _check_tree_path_contained(target, relative):
            raise ValueError(
                f"技能目标路径越界或包含符号链接，拒绝写入：{os.path.join(target, relative)}"
            )
    if migrating and not state_exists:
        print(
            f"MIGRATE {shorten(target)}：首次接管现有目录，已备份；未记录的文件按新版覆盖",
            file=sys.stderr,
        )
    state: dict[str, str] = {}
    root_real = os.path.realpath(target)
    for relative, data in expected.items():
        if not _check_tree_path_contained(target, relative):
            raise ValueError(
                f"技能目标路径越界或包含符号链接，拒绝写入：{os.path.join(target, relative)}"
            )
        path = os.path.join(target, relative)
        digest = _sha256(data)
        if os.path.isfile(path) and not os.path.islink(path):
            current = _read_bytes(path)
            if current == data:
                state[relative] = digest
                continue
            if relative in prior and prior[relative] != _sha256(current):
                print(f"SKIP {shorten(path)}：本地已修改，保留", file=sys.stderr)
                state[relative] = prior[relative]
                continue
            if relative not in prior and state_exists:
                print(f"CONFLICT {shorten(path)}：本地同名未托管文件，保留", file=sys.stderr)
                continue
            write_file(path, data)
            state[relative] = digest
            continue
        if os.path.lexists(path):
            remove_path(path)
        write_file(path, data)
        state[relative] = digest
    for relative, recorded in prior.items():
        if relative in expected:
            continue
        if not _check_tree_path_contained(target, relative):
            raise ValueError(
                f"技能目标路径越界或包含符号链接，拒绝写入：{os.path.join(target, relative)}"
            )
        path = os.path.join(target, relative)
        if os.path.isfile(path) and not os.path.islink(path) and _sha256(_read_bytes(path)) == recorded:
            os.unlink(path)
            parent = os.path.dirname(path)
            while True:
                if os.path.islink(parent):
                    break
                parent_real = os.path.realpath(parent)
                if parent_real == root_real or not parent_real.startswith(root_real + os.sep):
                    break
                try:
                    os.rmdir(parent)
                except OSError:
                    break
                parent = os.path.dirname(parent)
            print(f"REMOVE {shorten(path)}：上游已移除", file=sys.stderr)
        elif os.path.lexists(path):
            print(f"SKIP {shorten(path)}：本地已修改，保留", file=sys.stderr)
    write_file(
        os.path.join(target, SKILL_STATE),
        (json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode(),
    )


def check_action(action: dict) -> bool:
    target = action["target"]
    kind = action["kind"]
    if kind == "symlink":
        return _symlink_points_to(target, action["link"])
    if kind == "file":
        if os.path.islink(target) or not os.path.isfile(target):
            return False
        with open(target, "rb") as handle:
            return handle.read() == action["data"]
    if kind == "managed_file":
        if os.path.islink(target) or not os.path.isfile(target):
            return False
        return _read_bytes(target) == action["data"]
    if kind == "tree":
        return _check_tree(action)
    sys.exit(f"Error: 未知动作类型 {kind}")


def run_check(actions: list[dict]) -> int:
    failures = 0
    for action in actions:
        if check_action(action):
            print(f"OK   {shorten(action['target'])}")
        else:
            failures += 1
            print(f"DIFF {shorten(action['target'])}（{action['label']}）", file=sys.stderr)
    if failures:
        print(f"Error: {failures} 个目标与清单不一致", file=sys.stderr)
        return 1
    print("OK: 所有目标与清单一致；三宿主是否实际加载未验证")
    return 0


def remove_path(path: str) -> None:
    if os.path.islink(path) or os.path.isfile(path):
        os.unlink(path)
    elif os.path.isdir(path):
        shutil.rmtree(path)


def write_file(path: str, data: bytes) -> None:
    parent = os.path.dirname(path) or "."
    _ensure_dir(parent)
    fd, tmp = tempfile.mkstemp(dir=parent, prefix=".install.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        executable = path.endswith((".py", ".sh")) or data.startswith(b"#!")
        os.chmod(tmp, 0o755 if executable else 0o644)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def snapshot(target: str) -> dict:
    if os.path.islink(target):
        return {"prior": "symlink", "link": os.readlink(target)}
    if os.path.isdir(target):
        return {"prior": "dir"}
    if os.path.lexists(target):
        return {"prior": "file"}
    return {"prior": None}


def create_backup(actions: list[dict]) -> tuple[str, list[dict]]:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    backup_root = expand(BACKUP_ROOT)
    backup_dir = os.path.join(backup_root, stamp)
    staging_dir = os.path.join(backup_root, f".staging-{stamp}")
    _ensure_dir(backup_root)
    try:
        _ensure_dir(os.path.join(staging_dir, "files"))
        records = []
        for index, action in enumerate(actions):
            target = action["target"]
            record = {"target": target, "label": action["label"], **snapshot(target)}
            if record["prior"] in ("file", "dir"):
                stored_final = os.path.join(backup_dir, "files", str(index))
                stored = os.path.join(staging_dir, "files", str(index))
                if record["prior"] == "dir":
                    shutil.copytree(target, stored, symlinks=True)
                else:
                    shutil.copy2(target, stored, follow_symlinks=False)
                record["backup"] = stored_final
            records.append(record)
        manifest = {
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "actions": records,
        }
        write_file(
            os.path.join(staging_dir, "manifest.json"),
            (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode(),
        )
        os.rename(staging_dir, backup_dir)
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise
    return backup_dir, records


def apply_action(action: dict) -> None:
    target = action["target"]
    _ensure_dir(os.path.dirname(target) or ".")
    if action["kind"] == "file":
        write_file(target, action["data"])
    elif action["kind"] == "managed_file":
        write_file(target, action["data"])
    elif action["kind"] == "symlink":
        if os.path.lexists(target):
            remove_path(target)
        os.symlink(action["link"], target)
    elif action["kind"] == "tree":
        _apply_tree(action)
    else:
        sys.exit(f"Error: 未知动作类型 {action['kind']}")


def validate_action(action: dict) -> None:
    """拒绝静默替换非预期入口/规则文件，要求用户先核对旧布局。"""
    target = action["target"]
    if action["kind"] == "symlink" and os.path.lexists(target):
        if not os.path.islink(target):
            raise ValueError(f"入口已存在且不是软链，请先核对或移走：{target}")
        if not _symlink_points_to(target, action["link"]):
            raise ValueError(f"入口软链指向不同目标，请先核对或移走：{target}")
    if action["kind"] == "file" and os.path.islink(target):
        raise ValueError(f"目标是指向别处的软链，请先核对或移走：{target}")
    if action["kind"] == "managed_file" and os.path.lexists(target):
        if os.path.islink(target) or not os.path.isfile(target):
            raise ValueError(f"角色代理目标是软链或非普通文件，请先核对或移走：{target}")
        if AGENT_MARKER.encode("utf-8") not in _read_bytes(target):
            raise ValueError(f"角色代理已存在且缺少受管标记，拒绝覆盖：{target}")
    if action["kind"] == "tree":
        if os.path.lexists(target) and (
            os.path.islink(target) or not os.path.isdir(target)
        ):
            raise ValueError(f"技能目标是文件或软链，请先核对或移走：{target}")
        _validate_tree_ancestors(target)
        if os.path.isdir(target):
            state_status, prior, reason = _read_skill_state(target)
            if state_status == "invalid":
                raise ValueError(
                    f"{reason}；拒绝覆盖安装，请先核对、修复或移走该状态文件"
                )
            expected_relatives = set(tree_files(action))
            keys = expected_relatives | (set(prior) if prior else set())
            for relative in sorted(keys):
                if not _check_tree_path_contained(target, relative):
                    raise ValueError(
                        f"技能目标路径越界或包含符号链接，拒绝写入：{os.path.join(target, relative)}"
                    )


def run_apply(actions: list[dict]) -> int:
    pending = [action for action in actions if not check_action(action)]
    if not pending:
        print("OK: 所有目标已是最新，无需写入")
        return 0
    # 写入前先完成全部只读校验，避免中途失败留下半套部署。
    for action in pending:
        try:
            validate_action(action)
        except ValueError as exc:
            sys.exit(f"Error: {exc}")
        if action["kind"] == "tree":
            tree_files(action)
    try:
        backup_dir, records = create_backup(pending)
    except Exception as exc:
        sys.exit(f"Error: 备份失败（{exc}）")
    applied_count = 0
    try:
        for action in pending:
            apply_action(action)
            applied_count += 1
            print(f"OK   {shorten(action['target'])}（{action['label']}）")
    except BaseException as exc:
        try:
            _restore_records(records[: applied_count + 1], rollback_pre=None)
        except Exception as rb_exc:
            sys.exit(
                f"Error: 应用失败（{exc}），且自动回滚失败（{rb_exc}）；"
                f"原备份保留于 {shorten(backup_dir)}，请手动执行 scripts/install.py --rollback"
            )
        if isinstance(exc, KeyboardInterrupt):
            print(
                f"已中断：应用失败（{exc}）；已自动回滚原状态；"
                f"备份保留于 {shorten(backup_dir)}；如需手动恢复：scripts/install.py --rollback",
                file=sys.stderr,
            )
            raise
        sys.exit(
            f"Error: 应用失败（{exc}）；已自动回滚原状态；"
            f"备份保留于 {shorten(backup_dir)}；如需手动恢复：scripts/install.py --rollback"
        )
    print(f"已备份原状态到 {shorten(backup_dir)}；回滚：scripts/install.py --rollback")
    return 0


def _load_backup_records(backup_dir: str) -> list[dict]:
    manifest_path = os.path.join(backup_dir, "manifest.json")
    if not os.path.isfile(manifest_path):
        sys.exit(f"Error: 备份不存在或不完整：{shorten(backup_dir)}")
    try:
        with open(manifest_path, encoding="utf-8") as handle:
            manifest = parse_json_text(handle.read())
    except (OSError, UnicodeDecodeError, ConfigError, ValueError, RecursionError):
        sys.exit(f"Error: 备份清单损坏或不完整：{shorten(backup_dir)}")
    records = manifest.get("actions") if isinstance(manifest, dict) else None
    if not isinstance(records, list):
        sys.exit(f"Error: 备份清单损坏：actions 缺失或不是数组（{shorten(backup_dir)}）")
    for record in records:
        if not isinstance(record, dict):
            sys.exit(f"Error: 备份清单损坏：actions 项不是对象（{shorten(backup_dir)}）")
        target = record.get("target")
        label = record.get("label")
        prior = record.get("prior")
        if (
            not isinstance(target, str)
            or not target
            or not os.path.isabs(target)
            or not isinstance(label, str)
            or "prior" not in record
            or prior not in (None, "symlink", "file", "dir")
        ):
            sys.exit(f"Error: 备份清单损坏：目标记录不合法（{shorten(backup_dir)}）")
        if prior == "symlink":
            link = record.get("link")
            if not isinstance(link, str) or not link:
                sys.exit(f"Error: 备份缺少软链目标，拒绝回滚：{target}")
        elif prior in ("file", "dir"):
            backup = record.get("backup")
            if not isinstance(backup, str) or not backup:
                sys.exit(f"Error: 备份不完整，拒绝回滚：{target}")
    return records


def _restore_records(records: list[dict], rollback_pre: str | None = None) -> None:
    """逆序恢复记录；rollback_pre 非空时先把目标当前状态保存到该目录。"""
    for index in reversed(range(len(records))):
        record = records[index]
        target = record["target"]
        if os.path.lexists(target):
            if rollback_pre is not None:
                stored = os.path.join(rollback_pre, str(index))
                if os.path.islink(target):
                    with open(stored + ".link", "w", encoding="utf-8") as handle:
                        handle.write(os.readlink(target))
                elif os.path.isdir(target):
                    shutil.copytree(target, stored, symlinks=True)
                else:
                    shutil.copy2(target, stored, follow_symlinks=False)
            remove_path(target)
        if record["prior"] is None:
            continue
        _ensure_dir(os.path.dirname(target) or ".")
        if record["prior"] == "symlink":
            os.symlink(record["link"], target)
        elif record["prior"] == "dir":
            shutil.copytree(record["backup"], target, symlinks=True)
        else:
            shutil.copy2(record["backup"], target, follow_symlinks=False)
        print(f"OK   已恢复 {shorten(target)}（{record['label']}）")


def run_rollback(requested: str) -> int:
    base = expand(BACKUP_ROOT)
    if not os.path.isdir(base):
        sys.exit(f"Error: 没有备份目录 {shorten(base)}")
    candidates = sorted(
        name
        for name in os.listdir(base)
        if not name.startswith(".") and os.path.isdir(os.path.join(base, name))
    )
    if not candidates:
        sys.exit(f"Error: {shorten(base)} 下没有备份")
    stamp = candidates[-1] if requested == "latest" else requested
    if stamp not in candidates:
        sys.exit(f"Error: 备份 {stamp} 不存在；可选：{candidates[-5:]}")
    backup_dir = os.path.join(base, stamp)
    records = _load_backup_records(backup_dir)

    home = os.path.abspath(os.path.expanduser("~"))
    home_real = os.path.realpath(home)
    for record in records:
        target = record["target"]
        parent_real = os.path.realpath(os.path.dirname(target) or ".")
        if parent_real != home_real and not parent_real.startswith(home_real + os.sep):
            sys.exit(f"Error: 备份目标父目录不在 HOME 内，拒绝回滚：{target}")
        prior = record["prior"]
        if prior == "symlink":
            continue
        elif prior in ("file", "dir"):
            backup = record["backup"]
            valid = os.path.isfile(backup) if prior == "file" else os.path.isdir(backup)
            if not valid:
                sys.exit(f"Error: 备份不完整，拒绝回滚：{target}")
            backup_real = os.path.realpath(backup)
            root_real = os.path.realpath(backup_dir)
            if not backup_real.startswith(root_real + os.sep):
                sys.exit(f"Error: 备份路径越界，拒绝回滚：{target}")

    pre_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    rollback_pre = os.path.join(backup_dir, f"rollback-pre-{pre_stamp}")
    try:
        _ensure_dir(rollback_pre)
    except Exception as exc:
        sys.exit(f"Error: 回滚失败（{exc}）")
    try:
        _restore_records(records, rollback_pre=rollback_pre)
    except Exception as exc:
        sys.exit(
            f"Error: 回滚失败（{exc}）；回滚前状态保存在 {shorten(rollback_pre)}"
        )
    print(f"已回滚到 {shorten(backup_dir)}；回滚前状态存于 {os.path.basename(rollback_pre)}/")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Agent 规则/技能声明式安装器")
    component = parser.add_mutually_exclusive_group()
    component.add_argument("--rules", action="store_const", const="rules", dest="component", help="同步规则与 hook")
    component.add_argument("--skills", action="store_const", const="skills", dest="component", help="安装技能、技能链接与角色代理")
    component.add_argument("--all", action="store_const", const="all", dest="component", help="规则、技能与角色代理")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_const", const="check", dest="action", help="只读核对（默认）")
    action.add_argument("--apply", action="store_const", const="apply", dest="action", help="备份后写入")
    action.add_argument("--rollback", nargs="?", const="latest", metavar="TIMESTAMP", help="回滚到最近或指定备份")
    parser.add_argument("--compose", action="store_true", help="将合成后的全局规则输出到 stdout")
    parser.add_argument("--profile", default=None, help="工程风格 profile 名（默认 default）")
    parser.add_argument("--source-root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    args = parser.parse_args()

    if args.compose and (
        args.action is not None or args.rollback is not None or args.component is not None
    ):
        parser.error(
            "--compose 不能与动作（--check/--apply/--rollback）或组件（--rules/--skills/--all）同时使用"
        )
    if args.rollback is not None and (
        args.component is not None or args.profile is not None
    ):
        parser.error(
            "--rollback 不能与组件（--rules/--skills/--all）或显式 --profile 同时使用"
        )
    if args.rollback is not None:
        with _install_lock():
            return run_rollback(args.rollback)

    profile = "default" if args.profile is None else args.profile
    if not profile.replace("-", "").replace("_", "").isalnum():
        sys.exit("Error: profile 名只能包含字母、数字、- 与 _")
    root = os.path.abspath(args.source_root)
    manifest = load_manifest(os.path.dirname(os.path.abspath(__file__)))

    if args.compose:
        spec = manifest["rules"]["compose"]
        base = read_text_source(root, spec["base"])
        profile_text = read_text_source(root, f"agent-rules/profiles/{profile}.md")
        sys.stdout.buffer.write(compose(base, profile_text))
        return 0

    component = args.component or "rules"
    actions = build_actions(manifest, component, root, profile)
    print(f"组件：{component}；动作：{'写入' if args.action == 'apply' else '核对'}")
    if args.action == "apply":
        with _install_lock():
            return run_apply(actions)
    return run_check(actions)


if __name__ == "__main__":
    raise SystemExit(main())
