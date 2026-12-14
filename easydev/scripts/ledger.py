#!/usr/bin/env python3
"""EasyDev 任务账本：原子递增 d/r/尝试计数并校验上限（Python 3.9+）。

账本 `ledger.json` 落在任务目录，由本脚本独占写入；主代理只调命令推进阶段，
不再靠提示词记忆预算。上限固定为审查预算 d/3、r/5 与同根因尝试 3 次。
"""

from __future__ import annotations

import argparse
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


def load(directory: str) -> dict:
    path = os.path.join(directory, LEDGER)
    if not os.path.isfile(path):
        sys.exit(f"Error: {path} 不存在，先运行 ledger.py init --dir {directory}")
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if data.get("version") != 1:
        sys.exit(f"Error: {path} 版本不受支持（预期 1）")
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
    """默认只回单行摘要，避免多轮 bump 把持续增长的 events 反复灌回主代理上下文。"""
    print(json.dumps(data if verbose else summary(data), ensure_ascii=False, indent=2 if verbose else None))


def bump(directory: str, kind: str, issue: str, note: str, verbose: bool) -> int:
    """读-改-写在文件锁内完成，并发递增不会丢计数。"""
    lock_path = os.path.join(directory, ".ledger.lock")
    with open(lock_path, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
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
    init_cmd.add_argument("--verbose", action="store_true", help="输出全量账本（含事件历史）")

    bump_cmd = sub.add_parser("bump", help="递增计数，达上限时以 3 退出")
    bump_cmd.add_argument("kind", choices=("d", "r", "attempt"))
    bump_cmd.add_argument("--dir", required=True, help="任务目录")
    bump_cmd.add_argument("--issue", help="尝试计数的问题标识（attempt 必填）")
    bump_cmd.add_argument("--note", default="", help="事件备注")
    bump_cmd.add_argument("--verbose", action="store_true", help="输出全量账本（含事件历史）")

    status_cmd = sub.add_parser("status", help="输出账本摘要与剩余额度")
    status_cmd.add_argument("--dir", required=True, help="任务目录")
    status_cmd.add_argument("--verbose", action="store_true", help="输出全量账本（含事件历史）")

    extend_cmd = sub.add_parser("extend", help="经用户授权上调上限（沿用原账本）")
    extend_cmd.add_argument("--dir", required=True, help="任务目录")
    extend_cmd.add_argument("--d-max", type=int)
    extend_cmd.add_argument("--r-max", type=int)
    extend_cmd.add_argument("--attempt-max", type=int)
    extend_cmd.add_argument("--verbose", action="store_true", help="输出全量账本（含事件历史）")

    args = parser.parse_args()
    if not os.path.isdir(args.dir):
        sys.exit(f"Error: 任务目录不存在：{args.dir}")

    if args.cmd == "init":
        path = os.path.join(args.dir, LEDGER)
        if os.path.exists(path):
            sys.exit(f"Error: {path} 已存在，拒绝覆盖")
        counters = {"d": args.d, "r": args.r}
        for kind, used in counters.items():
            if not 0 <= used <= CAPS[kind]:
                sys.exit(f"Error: --{kind} 须在 0..{CAPS[kind]} 之间（收到 {used}）")
        attempts = {}
        for item in args.attempt:
            if item.count("=") != 1:
                sys.exit(f"Error: --attempt 须为 ISSUE=USED（收到 {item!r}）")
            issue, raw = item.split("=")
            if not issue:
                sys.exit(f"Error: --attempt 问题号不能为空（收到 {item!r}）")
            if not re.fullmatch(r"[0-9]+", raw):
                sys.exit(f"Error: --attempt 次数须为整数（收到 {item!r}）")
            used = int(raw)
            if not 0 <= used <= CAPS["attempt"]:
                sys.exit(f"Error: --attempt 次数须在 0..{CAPS['attempt']} 之间（收到 {item!r}）")
            if issue in attempts:
                sys.exit(f"Error: --attempt 问题号重复：{issue}")
            attempts[issue] = used
        data = {
            "version": 1,
            "task": args.task,
            "created_at": now(),
            "updated_at": now(),
            "caps": dict(CAPS),
            "counters": counters,
            "attempts": attempts,
            "events": [],
        }
        if any(counters.values()) or attempts:
            inherited = {"d": args.d, "r": args.r, "attempt": attempts}
            data["events"].append(
                {
                    "at": data["created_at"],
                    "kind": "init",
                    "issue": None,
                    "note": json.dumps(inherited, ensure_ascii=False, sort_keys=True),
                }
            )
        save(args.dir, data)
        emit(data, args.verbose)
        return 0

    if args.cmd == "bump":
        if args.kind == "attempt" and not args.issue:
            sys.exit("Error: bump attempt 需要 --issue <问题号>")
        return bump(args.dir, args.kind, args.issue or "", args.note, args.verbose)

    if args.cmd == "extend":
        updates = {"d": args.d_max, "r": args.r_max, "attempt": args.attempt_max}
        updates = {kind: value for kind, value in updates.items() if value is not None}
        if not updates:
            sys.exit("Error: extend 至少指定 --d-max/--r-max/--attempt-max 之一")
        lock_path = os.path.join(args.dir, ".ledger.lock")
        with open(lock_path, "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            data = load(args.dir)
            used = {
                "d": data["counters"]["d"],
                "r": data["counters"]["r"],
                "attempt": max(data["attempts"].values(), default=0),
            }
            for kind, value in updates.items():
                if value < used[kind]:
                    sys.exit(f"Error: {kind} 新上限 {value} 小于已用 {used[kind]}")
                data["caps"][kind] = value
            data["updated_at"] = now()
            data["events"].append(
                {"at": data["updated_at"], "kind": "extend", "issue": None, "note": str(updates)}
            )
            save(args.dir, data)
        emit(data, args.verbose)
        return 0

    data = load(args.dir)
    if args.verbose:
        # verbose 是默认输出的超集：既给事件历史，也保留 remaining。
        print(json.dumps({"ledger": data, "remaining": summary(data)["remaining"]}, ensure_ascii=False, indent=2))
    else:
        emit(data, False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
