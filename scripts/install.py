#!/usr/bin/env python3
"""DSH 声明式安装器：部署全局规则、钩子脚本与共享技能，支持校验、备份与回滚。

源文件与目标路径全部由 `scripts/sync-manifest.json` 声明。仅支持 DSH：规则入口
固定软链到 DSH 的 AGENTS.md，技能装到共享的 ~/.agents/skills。
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone

MANIFEST = "sync-manifest.json"
PROFILE_MARK = "<!-- PROFILE -->"
GENERATED = (
    "<!-- 生成文件：改 agent-rules/base.md 与 profiles/<profile>.md 后重新运行 "
    "scripts/install.py --compose -->\n"
)
BACKUP_ROOT = "~/.config/agent-rules/.backups"
LOCK_PATH = "~/.config/agent-rules/.install.lock"
SKILL_STATE = ".install-state.json"


def expand(path: str) -> str:
    return os.path.expanduser(path)


def shorten(path: str) -> str:
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home + os.sep) else path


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


def load_manifest(script_dir: str) -> dict:
    path = os.path.join(script_dir, MANIFEST)
    if not os.path.isfile(path):
        sys.exit(f"Error: 缺少安装清单 {path}")
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if data.get("version") != 2:
        sys.exit(f"Error: {path} 版本不受支持（预期 2）")
    return data


def read_source(root: str, remote_base: str | None, relpath: str) -> bytes:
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
    component: str,
    root: str,
    remote_base: str | None,
    profile: str,
) -> list[dict]:
    actions: list[dict] = []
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
        actions.append(
            {
                "kind": "symlink",
                "target": expand(spec["entry"]),
                "link": expand(spec["target"]),
                "label": "DSH 规则入口",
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


def _read_skill_state(target: str) -> dict | None:
    path = os.path.join(target, SKILL_STATE)
    if not os.path.isfile(path):
        return None
    try:
        data = json.loads(_read_bytes(path).decode("utf-8"))
    except (OSError, ValueError, RecursionError):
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
    expected = _expected_files(action)
    migrating = os.path.isdir(target) and bool(os.listdir(target))
    _ensure_dir(target)
    prior_raw = _read_skill_state(target)
    prior = prior_raw or {}
    state_exists = prior_raw is not None
    if migrating and not state_exists:
        print(
            f"MIGRATE {shorten(target)}：首次接管现有目录，已备份；未记录的文件按新版覆盖",
            file=sys.stderr,
        )
    state: dict[str, str] = {}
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
            parent = os.path.dirname(path)
            while parent != target and parent.startswith(target + os.sep):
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
        return os.path.islink(target) and os.readlink(target) == action["link"]
    if kind == "file":
        if os.path.islink(target) or not os.path.isfile(target):
            return False
        with open(target, "rb") as handle:
            return handle.read() == action["data"]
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
    print("OK: 所有目标与清单一致；DSH 是否实际加载未验证")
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


def create_backup(actions: list[dict]) -> str:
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
    return backup_dir


def apply_action(action: dict) -> None:
    target = action["target"]
    _ensure_dir(os.path.dirname(target) or ".")
    if action["kind"] == "file":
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
    if action["kind"] == "symlink" and os.path.lexists(target) and not os.path.islink(target):
        raise ValueError(f"入口已存在且不是软链，请先核对或移走：{target}")
    if action["kind"] == "file" and os.path.islink(target):
        raise ValueError(f"目标是指向别处的软链，请先核对或移走：{target}")
    if action["kind"] == "tree" and os.path.lexists(target) and (
        os.path.islink(target) or not os.path.isdir(target)
    ):
        raise ValueError(f"技能目标是文件或软链，请先核对或移走：{target}")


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
        backup_dir = create_backup(pending)
    except Exception as exc:
        sys.exit(f"Error: 备份失败（{exc}）")
    try:
        for action in pending:
            apply_action(action)
            print(f"OK   {shorten(action['target'])}（{action['label']}）")
    except Exception as exc:
        sys.exit(
            f"Error: 应用失败（{exc}）；已备份原状态到 {shorten(backup_dir)}；"
            "回滚：scripts/install.py --rollback"
        )
    print(f"已备份原状态到 {shorten(backup_dir)}；回滚：scripts/install.py --rollback")
    return 0


def _load_backup_records(backup_dir: str) -> list[dict]:
    manifest_path = os.path.join(backup_dir, "manifest.json")
    if not os.path.isfile(manifest_path):
        sys.exit(f"Error: 备份不存在或不完整：{shorten(backup_dir)}")
    try:
        with open(manifest_path, encoding="utf-8") as handle:
            manifest = json.load(handle)
    except (OSError, UnicodeDecodeError, ValueError, RecursionError):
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
            _ensure_dir(os.path.dirname(target) or ".")
            if record["prior"] == "symlink":
                os.symlink(record["link"], target)
            elif record["prior"] == "dir":
                shutil.copytree(record["backup"], target, symlinks=True)
            else:
                shutil.copy2(record["backup"], target, follow_symlinks=False)
            print(f"OK   已恢复 {shorten(target)}（{record['label']}）")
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
    component.add_argument("--skills", action="store_const", const="skills", dest="component", help="安装技能运行时文件")
    component.add_argument("--all", action="store_const", const="all", dest="component", help="规则与技能")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_const", const="check", dest="action", help="只读核对（默认）")
    action.add_argument("--apply", action="store_const", const="apply", dest="action", help="备份后写入")
    action.add_argument("--rollback", nargs="?", const="latest", metavar="TIMESTAMP", help="回滚到最近或指定备份")
    parser.add_argument("--compose", action="store_true", help="将合成后的全局规则输出到 stdout")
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
        with _install_lock():
            return run_rollback(args.rollback)

    component = args.component or "rules"
    actions = build_actions(manifest, component, root, args.remote_base, args.profile)
    if component in ("skills", "all") and args.remote_base:
        for spec in manifest["skills"].values():
            if not os.path.isdir(os.path.join(root, spec["source"])):
                sys.exit("Error: 远程模式只支持 --rules；技能安装请在本地仓库运行")
    print(f"组件：{component}；动作：{'写入' if args.action == 'apply' else '核对'}")
    if args.action == "apply":
        with _install_lock():
            return run_apply(actions)
    return run_check(actions)


if __name__ == "__main__":
    raise SystemExit(main())
