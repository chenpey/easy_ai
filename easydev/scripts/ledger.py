#!/usr/bin/env python3
"""EasyDev 任务账本：原子递增 d/r/尝试计数并校验上限（Python 3.9+）。

账本 `ledger.json` 落在任务目录，由本脚本独占写入；主代理只调命令推进阶段，
不再靠提示词记忆预算。上限固定为审查预算 d/3、r/5 与同根因尝试 3 次。
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from typing import Dict

CAPS: Dict[str, int] = {"d": 3, "r": 5, "attempt": 3}
LEDGER = "ledger.json"


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _is_nonneg_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _reject_duplicate_keys(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"重复键 {key!r}")
        result[key] = value
    return result


@contextlib.contextmanager
def _locked(directory: str):
    lock_path = os.path.join(directory, ".ledger.lock")
    with open(lock_path, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def load(directory: str) -> dict:
    path = os.path.join(directory, LEDGER)
    if not os.path.isfile(path):
        sys.exit(f"Error: {path} 不存在，先运行 ledger.py init --dir {directory}")
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle, object_pairs_hook=_reject_duplicate_keys)
    except UnicodeDecodeError as exc:
        sys.exit(f"Error: {path} 不是合法 UTF-8 文本：{exc}")
    except json.JSONDecodeError as exc:
        sys.exit(f"Error: {path} JSON 损坏（第 {exc.lineno} 行第 {exc.colno} 列）：{exc.msg}")
    except RecursionError:
        sys.exit(f"Error: {path} JSON 嵌套过深")
    except ValueError as exc:
        sys.exit(f"Error: {path} JSON 损坏：{exc}")
    except OSError as exc:
        sys.exit(f"Error: 无法读取 {path}：{exc}")
    if not isinstance(data, dict):
        sys.exit(f"Error: {path} 根必须是 JSON 对象（实际为 {type(data).__name__}）")
    version = data.get("version")
    if isinstance(version, bool) or version != 1:
        sys.exit(f"Error: {path} 版本不受支持（预期 1）")
    caps = data.get("caps")
    if not isinstance(caps, dict) or any(
        not _is_nonneg_int(caps.get(kind)) for kind in ("d", "r", "attempt")
    ):
        sys.exit(f"Error: {path} 结构损坏：caps.d/r/attempt 须为非负整数")
    counters = data.get("counters")
    if not isinstance(counters, dict) or any(
        not _is_nonneg_int(counters.get(kind)) for kind in ("d", "r")
    ):
        sys.exit(f"Error: {path} 结构损坏：counters.d/r 须为非负整数")
    attempts = data.get("attempts")
    if not isinstance(attempts, dict) or any(
        not isinstance(issue, str) or not _is_nonneg_int(used)
        for issue, used in attempts.items()
    ):
        sys.exit(f"Error: {path} 结构损坏：attempts 须为 问题号→非负整数 的对象")
    if any(counters[kind] > caps[kind] for kind in ("d", "r")):
        sys.exit(f"Error: {path} 结构损坏：counters 超过 caps")
    if any(not issue.strip() for issue in attempts):
        sys.exit(f"Error: {path} 结构损坏：attempts 问题号不能为空")
    if any(used > caps["attempt"] for used in attempts.values()):
        sys.exit(f"Error: {path} 结构损坏：attempts 超过 caps.attempt")
    if not isinstance(data.get("events"), list):
        sys.exit(f"Error: {path} 结构损坏：events 须为数组")
    return data


def save(directory: str, data: dict) -> None:
    """同目录临时文件 + fsync + os.replace，保证中断时账本仍是完整 JSON。"""
    path = os.path.join(directory, LEDGER)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".ledger.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def summary(data: dict) -> dict:
    """单行摘要：只有计数、上限、余量与事件条数。"""
    caps, counters = data["caps"], data["counters"]
    return {
        "task": data.get("task", ""),
        "counters": counters,
        "caps": caps,
        "remaining": {
            "d": caps["d"] - counters["d"],
            "r": caps["r"] - counters["r"],
            "stage_review": max(0, caps["r"] - 2 - counters["r"]),
            "attempt": {issue: caps["attempt"] - used for issue, used in data["attempts"].items()},
        },
        "events": len(data["events"]),
    }


def emit(data: dict, verbose: bool) -> None:
    """默认只回单行摘要；--verbose 输出全量账本与剩余额度（默认输出的超集）。"""
    payload = {"ledger": data, "remaining": summary(data)["remaining"]} if verbose else summary(data)
    print(json.dumps(payload, ensure_ascii=False, indent=2 if verbose else None))


def bump(directory: str, kind: str, issue: str, note: str, verbose: bool) -> int:
    """读-改-写在文件锁内完成，并发递增不会丢计数。"""
    with _locked(directory):
        data = load(directory)
        if kind == "attempt":
            used = data["attempts"].get(issue, 0)
        else:
            used = data["counters"][kind]
        if used >= data["caps"][kind]:
            print(
                json.dumps(
                    {"kind": kind, "issue": issue if kind == "attempt" else None,
                     "used": used, "cap": data["caps"][kind], "state": "capped"},
                    ensure_ascii=False,
                )
            )
            return 3
        if kind == "attempt":
            data["attempts"][issue] = used + 1
        else:
            data["counters"][kind] = used + 1
        data["updated_at"] = now()
        data["events"].append(
            {"at": data["updated_at"], "kind": kind,
             "issue": issue if kind == "attempt" else None, "note": note}
        )
        save(directory, data)
    emit(data, verbose)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="EasyDev 任务账本（ledger.json）")
    sub = parser.add_subparsers(dest="cmd", required=True)

    init_cmd = sub.add_parser("init", help="创建任务账本")
    init_cmd.add_argument("--dir", required=True, help="任务目录")
    init_cmd.add_argument("--task", default="", help="任务摘要")
    init_cmd.add_argument("--d", type=int, default=0, help="继承的已用设计审查轮次（如 normal 转 full）")
    init_cmd.add_argument("--r", type=int, default=0, help="继承的已用施工审核轮次（如 normal 转 full）")
    init_cmd.add_argument("--attempt",
        action="append",
        default=[],
        metavar="ISSUE=USED",
        help="继承的已用尝试次数，可重复（如 normal 转 full）",
    )
    init_cmd.add_argument("--verbose", action="store_true", help="输出全量账本与剩余额度（{ledger, remaining}）")

    bump_cmd = sub.add_parser("bump", help="递增计数，达上限时以 3 退出")
    bump_cmd.add_argument("kind", choices=("d", "r", "attempt"))
    bump_cmd.add_argument("--dir", required=True, help="任务目录")
    bump_cmd.add_argument("--issue", help="尝试计数的问题标识（attempt 必填）")
    bump_cmd.add_argument("--note", default="", help="事件备注")
    bump_cmd.add_argument("--verbose", action="store_true", help="输出全量账本与剩余额度（{ledger, remaining}）")

    status_cmd = sub.add_parser("status", help="输出账本摘要与剩余额度")
    status_cmd.add_argument("--dir", required=True, help="任务目录")
    status_cmd.add_argument("--verbose", action="store_true", help="输出全量账本与剩余额度（{ledger, remaining}）")

    extend_cmd = sub.add_parser("extend", help="经用户授权上调上限（沿用原账本）")
    extend_cmd.add_argument("--dir", required=True, help="任务目录")
    extend_cmd.add_argument("--d-max", type=int)
    extend_cmd.add_argument("--r-max", type=int)
    extend_cmd.add_argument("--attempt-max", type=int)
    extend_cmd.add_argument("--verbose", action="store_true", help="输出全量账本与剩余额度（{ledger, remaining}）")

    args = parser.parse_args()
    if not os.path.isdir(args.dir):
        sys.exit(f"Error: 任务目录不存在：{args.dir}")

    if args.cmd == "init":
        counters = {"d": args.d, "r": args.r}
        for kind, used in counters.items():
            if not 0 <= used <= CAPS[kind]:
                sys.exit(f"Error: --{kind} 须在 0..{CAPS[kind]} 之间（收到 {used}）")
        attempts = {}
        for item in args.attempt:
            if item.count("=") != 1:
                sys.exit(f"Error: --attempt 须为 ISSUE=USED（收到 {item!r}）")
            issue, raw = item.split("=")
            if not issue.strip():
                sys.exit(f"Error: --attempt 问题号不能为空（收到 {item!r}）")
            if not re.fullmatch(r"[0-9]+", raw):
                sys.exit(f"Error: --attempt 次数须为整数（收到 {item!r}）")
            used = int(raw)
            if not 0 <= used <= CAPS["attempt"]:
                sys.exit(f"Error: --attempt 次数须在 0..{CAPS['attempt']} 之间（收到 {item!r}）")
            if issue in attempts:
                sys.exit(f"Error: --attempt 问题号重复：{issue}")
            attempts[issue] = used
        path = os.path.join(args.dir, LEDGER)
        with _locked(args.dir):
            if os.path.lexists(path):
                sys.exit(f"Error: {path} 已存在，拒绝覆盖")
            ts = now()
            data = {
                "version": 1,
                "task": args.task,
                "created_at": ts,
                "updated_at": ts,
                "caps": dict(CAPS),
                "counters": counters,
                "attempts": attempts,
                "events": [],
            }
            if any(counters.values()) or attempts:
                inherited = {"d": args.d, "r": args.r, "attempt": attempts}
                data["events"].append(
                    {
                        "at": ts,
                        "kind": "init",
                        "issue": None,
                        "note": json.dumps(inherited, ensure_ascii=False, sort_keys=True),
                    }
                )
            save(args.dir, data)
        emit(data, args.verbose)
        return 0

    if args.cmd == "bump":
        if args.kind == "attempt" and not (args.issue or "").strip():
            sys.exit("Error: bump attempt 需要 --issue <问题号>")
        return bump(args.dir, args.kind, args.issue or "", args.note, args.verbose)

    if args.cmd == "extend":
        updates = {"d": args.d_max, "r": args.r_max, "attempt": args.attempt_max}
        updates = {kind: value for kind, value in updates.items() if value is not None}
        if not updates:
            sys.exit("Error: extend 至少指定 --d-max/--r-max/--attempt-max 之一")
        with _locked(args.dir):
            data = load(args.dir)
            used = {
                "d": data["counters"]["d"],
                "r": data["counters"]["r"],
                "attempt": max(data["attempts"].values(), default=0),
            }
            for kind, value in updates.items():
                if value < used[kind]:
                    sys.exit(f"Error: {kind} 新上限 {value} 小于已用 {used[kind]}")
                if value < data["caps"][kind]:
                    sys.exit(
                        f"Error: {kind} 新上限 {value} 低于当前上限 {data['caps'][kind]}；extend 仅用于上调"
                    )
                data["caps"][kind] = value
            data["updated_at"] = now()
            data["events"].append(
                {"at": data["updated_at"], "kind": "extend", "issue": None, "note": str(updates)}
            )
            save(args.dir, data)
        emit(data, args.verbose)
        return 0

    data = load(args.dir)
    emit(data, args.verbose)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
