#!/usr/bin/env python3
"""声明式安装器：按宿主部署 Agent 规则与技能，支持校验、备份与回滚。

宿主、源文件与目标路径全部由 `scripts/sync-manifest.json` 声明；新增宿主只需
在清单里加一条，不再维护平行数组与下标特判。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from typing import Dict, List, Optional

MANIFEST = "sync-manifest.json"
PROFILE_MARK = "<!-- PROFILE -->"
GENERATED = (
    "<!-- 生成文件：改 agent-rules/base.md 与 profiles/<profile>.md 后重新运行 "
    "scripts/install.py --compose -->\n"
)
BACKUP_ROOT = "~/.config/agent-rules/.backups"
SKILL_STATE = ".install-state.json"


def expand(path: str) -> str:
    return os.path.expanduser(path)


def shorten(path: str) -> str:
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home + os.sep) else path


def load_manifest(script_dir: str) -> dict:
    path = os.path.join(script_dir, MANIFEST)
    if not os.path.isfile(path):
        sys.exit(f"Error: 缺少安装清单 {path}")
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if data.get("version") != 1:
        sys.exit(f"Error: {path} 版本不受支持（预期 1）")
    return data


def read_source(root: str, remote_base: Optional[str], relpath: str) -> bytes:
    local = os.path.join(root, relpath)
    if os.path.isfile(local):
        with open(local, "rb") as handle:
            return handle.read()
    if remote_base:
        url = f"{remote_base.rstrip('/')}/{relpath}"
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.read()
        except OSError as exc:
            sys.exit(f"Error: 下载 {url} 失败：{exc}")
    sys.exit(f"Error: 源文件不存在：{local}")


def compose(base_text: str, profile_text: str) -> bytes:
    if PROFILE_MARK not in base_text:
        sys.exit(f"Error: base 规则缺少 {PROFILE_MARK} 占位符")
    return (GENERATED + base_text.replace(PROFILE_MARK, profile_text.strip())).encode()


def build_actions(
    manifest: dict,
    hosts: List[str],
    component: str,
    root: str,
    remote_base: Optional[str],
    profile: str,
) -> List[dict]:
    actions: List[dict] = []
    if component in ("rules", "all"):
        spec = manifest["rules"]["compose"]
        base = read_source(root, remote_base, spec["base"]).decode("utf-8")
        profile_path = f"agent-rules/profiles/{profile}.md"
        profile_text = read_source(root, remote_base, profile_path).decode("utf-8")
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
                    "data": read_source(root, remote_base, item["source"]),
                    "label": item["source"],
                }
            )
        for host in hosts:
            host_spec = manifest["rules"]["hosts"][host]
            actions.append(
                {
                    "kind": "symlink",
                    "target": expand(host_spec["entry"]),
                    "link": expand(spec["target"]),
                    "label": f"{host} 规则入口",
                }
            )
            for item in host_spec.get("files", []):
                actions.append(
                    {
                        "kind": "file",
                        "target": expand(item["target"]),
                        "data": read_source(root, remote_base, item["source"]),
                        "label": item["source"],
                    }
                )
            if "hooks" in host_spec:
                hooks = host_spec["hooks"]
                actions.append(
                    {
                        "kind": "hooks",
                        "target": expand(hooks["target"]),
                        "data": read_source(root, remote_base, hooks["source"]),
                        "label": f"{host} hooks",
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
            for host in hosts:
                link = spec.get("links", {}).get(host)
                if link:
                    actions.append(
                        {
                            "kind": "symlink",
                            "target": expand(link),
                            "link": expand(spec["target"]),
                            "label": f"{host} 技能链接",
                        }
                    )
    return actions


def tree_files(action: dict) -> Dict[str, str]:
    """返回 {相对路径: 源文件}；目录递归展开，缺失条目直接失败。"""
    files: Dict[str, str] = {}
    for item in action["include"]:
        source = os.path.join(action["source"], item)
        if os.path.isfile(source):
            files[item] = source
        elif os.path.isdir(source):
            for dirpath, _, names in os.walk(source):
                if "__pycache__" in dirpath:
                    continue
                for name in names:
                    if name.endswith(".pyc"):
                        continue
                    full = os.path.join(dirpath, name)
                    files[os.path.relpath(full, action["source"])] = full
        else:
            sys.exit(f"Error: 技能源文件不存在：{source}")
    return files


def hooks_payload(action: dict) -> dict:
    source = json.loads(action["data"])
    if not isinstance(source, dict):
        sys.exit(f"Error: hooks 源必须是 JSON 对象：{action['label']}")
    target = action["target"]
    current: dict = {}
    if os.path.islink(target) or (os.path.lexists(target) and not os.path.isfile(target)):
        raise ValueError(f"hooks 目标必须是普通文件：{target}")
    if os.path.isfile(target):
        with open(target, encoding="utf-8") as handle:
            current = json.load(handle)
        if not isinstance(current, dict):
            raise ValueError(f"hooks 目标必须是 JSON 对象：{target}")
    current.update(source)
    return current


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def _expected_files(action: dict) -> Dict[str, bytes]:
    return {relative: _read_bytes(source) for relative, source in tree_files(action).items()}


def _read_skill_state(target: str) -> Optional[dict]:
    path = os.path.join(target, SKILL_STATE)
    if not os.path.isfile(path):
        return None
    try:
        data = json.loads(_read_bytes(path).decode("utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _check_tree(action: dict) -> bool:
    target = action["target"]
    if os.path.islink(target) or not os.path.isdir(target):
        return False
    expected = _expected_files(action)
    prior = _read_skill_state(target)
    if prior is None:
        return False
    for relative, data in expected.items():
        path = os.path.join(target, relative)
        if not os.path.isfile(path) or os.path.islink(path):
            return False
        current = _read_bytes(path)
        if current == data:
            continue
        if prior.get(relative) == _sha256(current):
            return False  # 已安装旧版且本地未改，apply 会更新
        # 本地已修改：按约定保留，不判为部署不一致
    for relative, recorded in prior.items():
        if relative in expected:
            continue
        path = os.path.join(target, relative)
        if os.path.isfile(path) and not os.path.islink(path):
            if _sha256(_read_bytes(path)) == recorded:
                return False  # 上游已移除但本地仍是未改旧文件，apply 会清理
    return True


def _apply_tree(action: dict) -> None:
    """合并安装：覆盖未改旧版与新增文件，保留本地修改与自建文件。"""
    target = action["target"]
    expected = _expected_files(action)
    migrating = os.path.isdir(target) and bool(os.listdir(target))
    os.makedirs(target, exist_ok=True)
    prior_raw = _read_skill_state(target)
    prior = prior_raw or {}
    state_exists = prior_raw is not None
    if migrating and not state_exists:
        print(
            f"MIGRATE {shorten(target)}：首次接管现有目录，已备份；未记录的文件按新版覆盖",
            file=sys.stderr,
        )
    state: Dict[str, str] = {}
    for relative, data in expected.items():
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
        path = os.path.join(target, relative)
        if os.path.isfile(path) and not os.path.islink(path) and _sha256(_read_bytes(path)) == recorded:
            os.unlink(path)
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
        return os.path.islink(target) and os.readlink(target) == action["link"]
    if kind == "file":
        if os.path.islink(target) or not os.path.isfile(target):
            return False
        with open(target, "rb") as handle:
            return handle.read() == action["data"]
    if kind == "hooks":
        if os.path.islink(target) or not os.path.isfile(target):
            return False
        try:
            with open(target, encoding="utf-8") as handle:
                stored = json.load(handle)
        except (OSError, ValueError):
            return False
        source = json.loads(action["data"])
        return isinstance(stored, dict) and all(stored.get(key) == value for key, value in source.items())
    if kind == "tree":
        return _check_tree(action)
    sys.exit(f"Error: 未知动作类型 {kind}")


def host_installed(entry: str) -> bool:
    """宿主根目录或其父级存在即视为已安装，避免向未安装宿主写文件。"""
    home = os.path.expanduser("~")
    probe = os.path.dirname(expand(entry))
    while probe.startswith(home + os.sep) and probe != home:
        if os.path.isdir(probe):
            return True
        probe = os.path.dirname(probe)
    return False


def run_check(actions: List[dict]) -> int:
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
    print("OK: 所有目标与清单一致；宿主是否实际加载未验证")
    return 0


def remove_path(path: str) -> None:
    if os.path.islink(path) or os.path.isfile(path):
        os.unlink(path)
    elif os.path.isdir(path):
        shutil.rmtree(path)


def write_file(path: str, data: bytes) -> None:
    parent = os.path.dirname(path) or "."
    os.makedirs(parent, exist_ok=True)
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


def create_backup(actions: List[dict]) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    backup_dir = os.path.join(expand(BACKUP_ROOT), stamp)
    os.makedirs(os.path.join(backup_dir, "files"), exist_ok=True)
    records = []
    for index, action in enumerate(actions):
        target = action["target"]
        record = {"target": target, "label": action["label"], **snapshot(target)}
        if record["prior"] in ("file", "dir"):
            stored = os.path.join(backup_dir, "files", str(index))
            if record["prior"] == "dir":
                shutil.copytree(target, stored, symlinks=True)
            else:
                shutil.copy2(target, stored, follow_symlinks=False)
            record["backup"] = stored
        records.append(record)
    manifest = {"created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "actions": records}
    path = os.path.join(backup_dir, "manifest.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return backup_dir


def apply_action(action: dict) -> None:
    target = action["target"]
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    if action["kind"] == "file":
        write_file(target, action["data"])
    elif action["kind"] == "hooks":
        try:
            payload = hooks_payload(action)
        except ValueError as exc:
            sys.exit(f"Error: {exc}")
        write_file(target, (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode())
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
    if action["kind"] == "symlink" and os.path.lexists(target) and not os.path.islink(target):
        raise ValueError(f"入口已存在且不是软链，请先核对或移走：{target}")
    if action["kind"] == "file" and os.path.islink(target):
        raise ValueError(f"目标是指向别处的软链，请先核对或移走：{target}")
    if action["kind"] == "tree" and os.path.lexists(target) and (
        os.path.islink(target) or not os.path.isdir(target)
    ):
        raise ValueError(f"技能目标是文件或软链，请先核对或移走：{target}")


def run_apply(actions: List[dict]) -> int:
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
        if action["kind"] == "hooks":
            try:
                hooks_payload(action)
            except ValueError as exc:
                sys.exit(f"Error: {exc}")
    backup_dir = create_backup(pending)
    for action in pending:
        apply_action(action)
        print(f"OK   {shorten(action['target'])}（{action['label']}）")
    print(f"已备份原状态到 {shorten(backup_dir)}；回滚：scripts/install.py --rollback")
    return 0


def run_rollback(requested: str) -> int:
    base = expand(BACKUP_ROOT)
    if not os.path.isdir(base):
        sys.exit(f"Error: 没有备份目录 {shorten(base)}")
    candidates = sorted(name for name in os.listdir(base) if os.path.isdir(os.path.join(base, name)))
    if not candidates:
        sys.exit(f"Error: {shorten(base)} 下没有备份")
    stamp = candidates[-1] if requested == "latest" else requested
    if stamp not in candidates:
        sys.exit(f"Error: 备份 {stamp} 不存在；可选：{candidates[-5:]}")
    backup_dir = os.path.join(base, stamp)
    manifest_path = os.path.join(backup_dir, "manifest.json")
    if not os.path.isfile(manifest_path):
        sys.exit(f"Error: 备份不存在或不完整：{shorten(backup_dir)}")
    with open(manifest_path, encoding="utf-8") as handle:
        records = json.load(handle)["actions"]

    home = os.path.abspath(os.path.expanduser("~"))
    home_real = os.path.realpath(home)
    for record in records:
        target = record["target"]
        parent_real = os.path.realpath(os.path.dirname(target) or ".")
        if parent_real != home_real and not parent_real.startswith(home_real + os.sep):
            sys.exit(f"Error: 备份目标父目录不在 HOME 内，拒绝回滚：{target}")
        prior = record["prior"]
        if prior == "symlink":
            if not isinstance(record.get("link"), str):
                sys.exit(f"Error: 备份缺少软链目标，拒绝回滚：{target}")
        elif prior in ("file", "dir"):
            backup = record.get("backup")
            valid = os.path.isfile(backup) if prior == "file" else os.path.isdir(backup)
            if not backup or not valid:
                sys.exit(f"Error: 备份不完整，拒绝回滚：{target}")
            backup_real = os.path.realpath(backup)
            root_real = os.path.realpath(backup_dir)
            if not backup_real.startswith(root_real + os.sep):
                sys.exit(f"Error: 备份路径越界，拒绝回滚：{target}")

    pre_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    rollback_pre = os.path.join(backup_dir, f"rollback-pre-{pre_stamp}")
    os.makedirs(rollback_pre, exist_ok=True)
    for index in reversed(range(len(records))):
        record = records[index]
        target = record["target"]
        if os.path.lexists(target):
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
        os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
        if record["prior"] == "symlink":
            os.symlink(record["link"], target)
        elif record["prior"] == "dir":
            shutil.copytree(record["backup"], target, symlinks=True)
        else:
            shutil.copy2(record["backup"], target, follow_symlinks=False)
        print(f"OK   已恢复 {shorten(target)}（{record['label']}）")
    print(f"已回滚到 {shorten(backup_dir)}；回滚前状态存于 {os.path.basename(rollback_pre)}/")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Agent 规则/技能声明式安装器")
    component = parser.add_mutually_exclusive_group()
    component.add_argument("--rules", action="store_const", const="rules", dest="component", help="同步规则与 hook")
    component.add_argument("--skills", action="store_const", const="skills", dest="component", help="安装技能运行时文件")
    component.add_argument("--all", action="store_const", const="all", dest="component", help="规则与技能")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_const", const="check", dest="action", help="只读核对（默认）")
    action.add_argument("--apply", action="store_const", const="apply", dest="action", help="备份后写入")
    action.add_argument("--rollback", nargs="?", const="latest", metavar="TIMESTAMP", help="回滚到最近或指定备份")
    parser.add_argument("--compose", action="store_true", help="将合成后的全局规则输出到 stdout")
    parser.add_argument("--hosts", help="逗号分隔的宿主（默认只同步已安装宿主）")
    parser.add_argument("--profile", default="default", help="工程风格 profile 名（默认 default）")
    parser.add_argument("--source-root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    parser.add_argument("--remote-base", help="源文件缺失时从该 URL 前缀下载")
    args = parser.parse_args()

    root = os.path.abspath(args.source_root)
    manifest = load_manifest(os.path.dirname(os.path.abspath(__file__)))
    if not args.profile.replace("-", "").replace("_", "").isalnum():
        sys.exit("Error: profile 名只能包含字母、数字、- 与 _")

    if args.compose:
        spec = manifest["rules"]["compose"]
        base = read_source(root, args.remote_base, spec["base"]).decode("utf-8")
        profile = read_source(root, args.remote_base, f"agent-rules/profiles/{args.profile}.md").decode("utf-8")
        sys.stdout.buffer.write(compose(base, profile))
        return 0

    if args.rollback:
        return run_rollback(args.rollback)

    component = args.component or "rules"
    available = manifest["rules"]["hosts"]
    if args.hosts:
        hosts = [name.strip() for name in args.hosts.split(",") if name.strip()]
        unknown = [name for name in hosts if name not in available]
        if unknown:
            sys.exit(f"Error: 未知宿主 {unknown}；可选：{sorted(available)}")
    else:
        hosts = [
            name
            for name, spec in available.items()
            if host_installed(spec["entry"])
        ]
        if not hosts:
            sys.exit(
                "Error: 未检测到已安装宿主（~/.pi、~/.codex、~/.gemini）；"
                "用 --hosts 显式指定要同步的宿主"
            )

    actions = build_actions(manifest, hosts, component, root, args.remote_base, args.profile)
    if component in ("skills", "all") and args.remote_base:
        for spec in manifest["skills"].values():
            if not os.path.isdir(os.path.join(root, spec["source"])):
                sys.exit("Error: 远程模式只支持 --rules；技能安装请在本地仓库运行")
    print(f"宿主：{', '.join(hosts)}；组件：{component}；动作：{'写入' if args.action == 'apply' else '核对'}")
    if args.action == "apply":
        return run_apply(actions)
    return run_check(actions)


if __name__ == "__main__":
    raise SystemExit(main())
