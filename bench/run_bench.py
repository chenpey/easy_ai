#!/usr/bin/env python3
"""规则效果基准：把任务交给 Agent 命令执行，用隐藏检查判功能，用 diff 行数量代码。"""

import argparse
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = Path(__file__).resolve().parent / "tasks"
CHECK_TIMEOUT = 120
# 隐藏检查与 git 都不读用户级配置：避免宿主 hooks/签名/自动换行与 PYTEST_* 影响测量。
CLEAN_GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
TEST_DIRS = {"tests", "test", "__tests__"}


def rule_sha256():
    digest = hashlib.sha256()
    paths = [ROOT / "AGENTS.md", ROOT / "easydev" / "SKILL.md", *sorted((ROOT / "easydev" / "references").glob("*.md"))]
    for path in paths:
        digest.update(path.relative_to(ROOT).as_posix().encode("utf-8") + b"\0")
        digest.update(path.read_bytes() + b"\0")
    return digest.hexdigest()[:12]


def check_pytest_available():
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-B", "-c", "import pytest"],
            cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15,
        )
    except subprocess.TimeoutExpired:
        sys.exit(f"Error: 隔离模式 pytest 导入探测超时（{sys.executable}）。")
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"退出码 {proc.returncode}"
        sys.exit(
            f"Error: 当前解释器 ({sys.executable}) 在隔离模式 (-I) 下无法导入 pytest：\n{detail}\n"
            "请改用已安装 pytest 的环境运行（例如 `.venv/bin/python bench/run_bench.py ...`）。"
        )


def check_synced():
    try:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "install.py"), "--all", "--check"],
            cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30,
        )
    except subprocess.TimeoutExpired:
        sys.exit("Error: 规则同步校验超时（30s）；可先手动检查或传 `--skip-sync-check` 跳过。")
    if proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (proc.stdout, proc.stderr) if part.strip())
        body = f"\n{detail}" if detail else ""
        if "DIFF " in detail or "个目标与清单不一致" in detail:
            sys.exit(
                f"规则同步校验未通过（退出码 {proc.returncode}）：{body}\n"
                "若规则与已安装技能未同步，请先执行 `python3 scripts/install.py --all --apply`；离线测试可传 `--skip-sync-check`。"
            )
        sys.exit(f"规则同步校验执行失败（退出码 {proc.returncode}）：{body}")


def load_records(path):
    if not path or not path.exists():
        return []
    records = []
    # 中断可能留下截断的多字节字符，替换后交由 JSON 解析报「损坏」而不是整批崩掉。
    for lineno, line in enumerate(path.read_bytes().decode("utf-8", "replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            print(f"Warning: 跳过 {path} 第 {lineno} 行损坏的 JSONL 记录", file=sys.stderr)
            continue
        if not isinstance(obj, dict) or not isinstance(obj.get("label"), str) or not isinstance(obj.get("task"), str):
            print(f"Warning: 跳过 {path} 第 {lineno} 行非基准记录", file=sys.stderr)
            continue
        records.append(obj)
    return records


def append_record(path, record):
    needs_newline = False
    if path.exists() and path.stat().st_size > 0:
        with path.open("rb") as handle:
            handle.seek(-1, os.SEEK_END)
            needs_newline = handle.read(1) != b"\n"
    with path.open("a", encoding="utf-8") as handle:
        if needs_newline:
            handle.write("\n")
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def task_names():
    return sorted(p.name for p in TASKS.iterdir() if (p / "prompt.md").is_file())


TEST_FILE_RE = re.compile(r"^(?:test_.*|conftest\.py|.*_test\.py|.*\.(?:test|spec)\.[cm]?[jt]sx?)$")


def is_test_path(path):
    """按路径判测试代码：numstat 只给路径，且测试行数不该混进规则影响的实现体量。"""
    parts = Path(path).parts
    return any(part in TEST_DIRS for part in parts[:-1]) or bool(TEST_FILE_RE.match(parts[-1]))


def prepare(task, dest):
    shutil.copytree(TASKS / task / "repo", dest)


def check(task, workdir):
    """执行隐藏检查，返回 (passed, check_error)：通过为 (True, None)、断言失败为 (False, None)、
    执行失败（超时 / pytest 退出码非 0/1 / 启动 OSError）为 (False, 非空原因)。"""
    # 隐藏检查在 Agent 退出后才复制到独立临时目录（工作区外、与 .git 指针不同树）：
    # 运行期间磁盘上不存在该副本；这只防无意泄漏与工作区污染，不防同用户主动读取。
    # --rootdir 必须与检查文件同树：pytest 会把参数的父目录链当收集路径，
    # 从仓库路径（祖先含 /Users 等）上溯时会在沙箱下 PermissionError（退出码 4），判定全部失效。
    env = {k: v for k, v in os.environ.items() if k not in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    with tempfile.TemporaryDirectory(prefix=f"bench-{task}-check-") as hidden:
        check_path = Path(hidden) / "check.py"
        try:
            shutil.copyfile(TASKS / task / "check.py", check_path)
            proc = subprocess.Popen(
                [
                    sys.executable, "-I", "-B", "-c",
                    "import pytest, sys; sys.path.append(sys.argv[1]); raise SystemExit(pytest.main(sys.argv[2:]))",
                    str(workdir), "-q", "-p", "no:cacheprovider", "-o", "addopts=",
                    "--noconftest", "-c", os.devnull, "--rootdir", hidden, str(check_path),
                ],
                cwd=workdir,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            )
        except OSError as exc:
            reason = f"启动失败: {exc}"
            print(f"Warning: {task} 隐藏检查执行异常（{reason}）", file=sys.stderr)
            return False, reason
        try:
            stdout, stderr = proc.communicate(timeout=CHECK_TIMEOUT)
        except subprocess.TimeoutExpired:
            stop_group(proc)
            for stream in (proc.stdout, proc.stderr):
                if stream is not None:
                    stream.close()
            print(f"Warning: {task} 隐藏检查超时（{CHECK_TIMEOUT}s），样本按未通过计", file=sys.stderr)
            return False, f"timeout({CHECK_TIMEOUT}s)"
    # pytest: 0 全通过、1 断言失败、2 以上为中断/内部错误/用法错/未收集，后者不能算「题做错了」。
    if proc.returncode == 1:
        return False, None
    if proc.returncode != 0:
        tail = (stderr.strip() or stdout.strip()).splitlines()
        last = tail[-1] if tail else "无输出"
        print(f"Warning: {task} 隐藏检查执行异常（退出码 {proc.returncode}）：{last}", file=sys.stderr)
        return False, f"exit {proc.returncode}: {last}"
    return True, None


def _git_argv(*args):
    return [
        "git", "-c", "user.name=bench", "-c", "user.email=bench@localhost", "-c", "commit.gpgsign=false",
        "-c", "core.hooksPath=/dev/null", "-c", "core.quotePath=false", *args,
    ]


def _git_env(workdir, gitdir):
    return {**os.environ, **CLEAN_GIT_ENV, "GIT_DIR": str(gitdir), "GIT_WORK_TREE": str(workdir)}


def git(workdir, gitdir, *args):
    return subprocess.run(
        _git_argv(*args),
        cwd=workdir,
        env=_git_env(workdir, gitdir),
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=120,
    ).stdout


def _git_bytes(workdir, gitdir, *args, check=False):
    return subprocess.run(
        _git_argv(*args),
        cwd=workdir,
        env=_git_env(workdir, gitdir),
        stdin=subprocess.DEVNULL, capture_output=True, timeout=120, check=check,
    )


CACHE_DIRS = ("__pycache__", ".pytest_cache")


def _stage_workspace(workdir, gitdir):
    """初始提交与采集共用：强制暂存全部改动后只剔除两类缓存目录。"""
    git(workdir, gitdir, "add", "-A", "-f")
    cached = git(workdir, gitdir, "ls-files", "--cached", "-z").split("\0")
    excluded = [
        path for path in cached
        if path and any(part in CACHE_DIRS for part in Path(path).parts)
    ]
    for start in range(0, len(excluded), 200):
        git(workdir, gitdir, "rm", "--cached", "-q", "--", *excluded[start:start + 200])


def kill_group(pid, sig):
    try:
        os.killpg(pid, sig)
    except OSError:
        pass


def group_alive(pgid):
    """组内是否还有可信号的成员。ESRCH（组已空）与 EPERM（僵尸/无权信号）都按已退出处理。

    与 easyagy/scripts/agy_run.py 的 `_group_alive` 故意相反：那边把 EPERM 当「可能仍存活」，
    本模块在清理阶段把 EPERM 当「仅剩僵尸/无权信号」以免卡死；两脚本独立分发，不要合并。
    """
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return False


def stop_group(proc):
    """回收整个进程组：SIGTERM 后最多等 5s，仍存活则 SIGKILL，最后回收子进程。

    按组判定而非只等直接子进程：`shell=True` 下 /bin/sh 可能先退出，
    只 wait() 立刻返回，忽略 SIGTERM 的派生进程就成了孤儿。
    等待期间再次 Ctrl+C 也立即强杀，之后重新抛出。
    """
    kill_group(proc.pid, signal.SIGTERM)
    deadline = time.monotonic() + 5
    interrupted = False
    try:
        # 先 poll 回收已退出的直接子进程：僵尸留在组里会让 killpg 返回 EPERM
        while proc.poll() is None or group_alive(proc.pid):
            if time.monotonic() >= deadline:
                kill_group(proc.pid, signal.SIGKILL)
                break
            time.sleep(0.05)
    except KeyboardInterrupt:
        interrupted = True
        kill_group(proc.pid, signal.SIGKILL)
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()  # 成员 setsid 脱离进程组时，兜底按 pid 强杀
        proc.wait()
    if interrupted:
        raise KeyboardInterrupt


def run_once(task, agent, label, timeout, rule_hash, model, sync_checked, stdout_path=None):
    # harness 用独立临时目录（与工作区不同级）：Agent 的 `..` 只有工作区。
    # `.git` 指针会暴露 harness 路径，但该目录在运行期间只有 git 元数据——隐藏检查要到 Agent 退出后才写入。
    with tempfile.TemporaryDirectory(prefix=f"bench-{task}-") as tmp, tempfile.TemporaryDirectory(
        prefix=f"bench-{task}-harness-"
    ) as harness:
        workdir = Path(tmp) / "repo"
        gitdir = Path(harness) / "git"
        prepare(task, workdir)
        # git 元数据放在工作区外、`.git` 只留指针：Agent 仍可正常用 git，删掉 `.git` 也不打断本批测量。
        # --separate-git-dir 与 GIT_DIR 互斥，故 init 只做配置隔离。
        subprocess.run(
            ["git", "init", "-q", "--separate-git-dir", str(gitdir)],
            cwd=workdir, env={**os.environ, **CLEAN_GIT_ENV},
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=120,
        )
        (gitdir / "info").mkdir(parents=True, exist_ok=True)
        (gitdir / "info" / "exclude").write_text("__pycache__/\n.pytest_cache/\n", encoding="utf-8")
        _stage_workspace(workdir, gitdir)
        git(workdir, gitdir, "commit", "-qm", "base")
        base = git(workdir, gitdir, "rev-parse", "HEAD").strip()
        prompt = (TASKS / task / "prompt.md").read_text(encoding="utf-8").strip()
        start = time.monotonic()
        log_handle = None
        if stdout_path is not None:
            log_handle = stdout_path.open("wb")
        try:
            proc = subprocess.Popen(
                agent.replace("{prompt}", shlex.quote(prompt)),
                shell=True,
                cwd=workdir,
                stdin=subprocess.DEVNULL,
                # 未开启抓取时保持 DEVNULL：Agent 输出不能混进本进程的 JSON 记录。
                stdout=log_handle if log_handle is not None else subprocess.DEVNULL,
                stderr=subprocess.STDOUT if log_handle is not None else subprocess.DEVNULL,
                start_new_session=True,
            )
            # start_new_session 让 Agent 脱离本终端：正常结束、超时或 Ctrl+C 都必须在 finally 收尾整组并 wait，
            # 否则会留下孤儿进程，并与随后的临时目录清理竞态。
            try:
                exit_code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                exit_code = "timeout"
            finally:
                stop_group(proc)
        finally:
            if log_handle is not None:
                log_handle.close()
        seconds = round(time.monotonic() - start, 1)
        (gitdir / "index.lock").unlink(missing_ok=True)
        _stage_workspace(workdir, gitdir)
        added_src = added_test = deleted = files = 0
        src_paths = []
        bin_src_paths = []
        symlink_src_paths = []
        symlink_paths = {
            entry.partition("\t")[2]
            for entry in git(workdir, gitdir, "ls-files", "-s", "-z").split("\0")
            if entry.startswith("120000 ") and "\t" in entry
        }
        # --no-renames + core.quotePath=false：重命名按「新增+删除」计，中文路径保持原样才能被 pathspec 匹配。
        for line in git(workdir, gitdir, "diff", "--cached", "--numstat", "--no-renames", base).splitlines():
            plus, minus, path = line.split("\t", 2)
            files += 1
            is_test = is_test_path(path)
            # 二进制条目没有可加的行数，也不进 -U0 diff 的 pathspec；源码二进制按 40 字节一行估算。
            if plus == "-":
                if not is_test:
                    bin_src_paths.append(path)
                continue
            if is_test:
                added_test += int(plus)
            elif path in symlink_paths:
                symlink_src_paths.append(path)
            else:
                src_paths.append(path)
                added_src += int(plus)
            deleted += int(minus)
        # 体量只按源码新增文本量：按 hunk 取 + 行并去掉该前缀，压成一行但读不懂的实现会被 gzip 后体积暴露。
        # 边界只认 `diff --git ` 与 `@@`：拿 `--- `/`+++ ` 当文件头会把内容以 `-- ` 开头的删除行（diff 里是 `--- x`）误判成边界。
        added_chunks = []
        for start in range(0, len(src_paths), 200):
            diff_text = git(
                workdir, gitdir, "diff", "--cached", "-U0", "--no-renames", base, "--",
                *src_paths[start:start + 200],
            )
            in_hunk = False
            for line in diff_text.splitlines():
                if line.startswith("@@"):
                    in_hunk = True
                elif line.startswith("diff --git "):
                    in_hunk = False
                elif in_hunk and line.startswith("+"):
                    # 每行补回 diff 去掉的行尾换行：added_bytes 要与源码字节数可比。
                    added_chunks.append((line[1:] + "\n").encode("utf-8"))
        for path in symlink_src_paths:
            target = os.path.realpath(os.path.join(workdir, path))
            raw = b""
            if os.path.isfile(target):
                try:
                    with open(target, "rb") as handle:
                        raw = handle.read(8 * 1024 * 1024 + 1)
                except OSError as exc:
                    print(f"Warning: 无法读取软链源码 {path} -> {target}: {exc}", file=sys.stderr)
            else:
                print(f"Warning: 软链源码目标不可读 {path} -> {target}", file=sys.stderr)
            added_chunks.append(raw)
            added_src += max(1, (len(raw) + 39) // 40)
        for path in bin_src_paths:
            # 已删/已移出索引的二进制跳过；内容取索引字节，绝不跟随工作区软链。
            if _git_bytes(workdir, gitdir, "cat-file", "-e", f":{path}").returncode != 0:
                continue
            raw = _git_bytes(workdir, gitdir, "show", f":{path}", check=True).stdout
            added_chunks.append(raw)
            added_src += max(1, (len(raw) + 39) // 40)
        added_data = b"".join(added_chunks)
        passed, check_error = check(task, workdir)
        # check_error 非空表示隐藏检查执行失败（非「题做错」）；旧 JSONL 无此字段，读取方按空字符串/False 兼容。
        return {"label": label, "task": task, "passed": passed, "check_error": check_error or "",
                "added": added_src + added_test, "added_src": added_src, "added_test": added_test,
                # 空文本的 zlib 头也有 8 字节，按 0 记以免「什么都没写」看起来占了空间。
                "added_bytes": len(added_data), "added_gzip": len(zlib.compress(added_data, 9)) if added_data else 0,
                "deleted": deleted, "files": files, "seconds": seconds, "agent_exit": exit_code,
                "rule_sha256": rule_hash, "model": model, "sync_checked": sync_checked}


def clean_median(records, key, *, require_passed=False):
    """只取 Agent 正常退出且该键为有限数值的样本：超时/中断的体量不代表规则效果。

    require_passed=True 时还要求 passed is True（对比与基线口径）：失败 stub 不能拉低代码量。
    """
    values = [
        r[key] for r in records
        if type(r.get("agent_exit")) is int and r["agent_exit"] == 0
        and (not require_passed or r.get("passed") is True)
        and isinstance(r.get(key), (int, float)) and not isinstance(r.get(key), bool)
        and math.isfinite(r[key])
    ]
    return statistics.median(values) if values else "-"


def is_infra_record(record):
    """infra 异常：隐藏检查执行失败（check_error 非空）或 Agent 未以整数 0 正常退出（含 timeout）。"""
    return bool(record.get("check_error")) or not (
        type(record.get("agent_exit")) is int and record.get("agent_exit") == 0
    )


def pass_stats(groups, tasks, label):
    """某 label 的通过统计：总数与汇总表同口径（`passed is True`），per_task 给逐题的（通过, 运行）用于回归判定。"""
    per_task = {}
    for task in tasks:
        rs = groups.get((label, task), [])
        per_task[task] = (sum(r.get("passed") is True for r in rs), len(rs))
    return (
        sum(passed for passed, _ in per_task.values()),
        sum(total for _, total in per_task.values()),
        per_task,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", required=True, help="Agent 命令模板，{prompt} 替换为已转义的任务描述")
    parser.add_argument("--label", default="default", help="本组规则的标签，用于对比")
    parser.add_argument("--model", default="", help="可选：记录所用模型名，便于事后溯源")
    parser.add_argument("--tasks", help="逗号分隔的任务名，默认全部")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=900, help="单次 Agent 运行秒数上限")
    parser.add_argument("--out", type=Path, help="追加写入 JSONL 结果，汇总时包含文件内已有记录")
    parser.add_argument(
        "--baseline", metavar="LABEL",
        help="对比基线标签（默认取首个有通过样本且 added_src 可比的 label）",
    )
    parser.add_argument("--capture-stdout", action="store_true",
                        help="把每次运行的 Agent 输出（含 stderr）写入 --out 同目录 stdout/ 下的日志文件")
    parser.add_argument(
        "--fail-on-infra", action="store_true",
        help="仅当本次调用新产生的记录出现 infra 异常（check_error 非空，或 agent_exit 非 0 / 非整数如 timeout）时退出码 1；"
             "模型做题失败/断言失败不触发",
    )
    parser.add_argument("--skip-sync-check", action="store_true", help="跳过宿主规则同步一致性校验")
    args = parser.parse_args()
    if "{prompt}" not in args.agent:
        parser.error("--agent 必须包含 {prompt} 占位符")
    if "'{prompt}'" in args.agent or '"{prompt}"' in args.agent:
        parser.error("{prompt} 已按 shell 转义替换，不要再套引号（否则引号会破坏转义）")
    if args.runs < 1 or args.timeout < 1:
        parser.error("--runs 与 --timeout 必须 >= 1")
    if args.capture_stdout and not args.out:
        parser.error("--capture-stdout 必须同时给 --out：日志目录取 --out 所在目录下的 stdout/")
    if args.tasks is None:
        tasks = task_names()
    else:
        tasks = [name.strip() for name in args.tasks.split(",") if name.strip()]
        if not tasks:
            parser.error("--tasks 为空会静默跑全部任务，请省略该参数表示全量")
    unknown = sorted(set(tasks) - set(task_names()))
    if unknown:
        parser.error(f"未知任务: {', '.join(unknown)}")
    for task in tasks:
        task_dir = TASKS / task
        missing = [
            name for name, present in (
                ("prompt.md", (task_dir / "prompt.md").is_file()),
                ("check.py", (task_dir / "check.py").is_file()),
                ("repo", (task_dir / "repo").is_dir()),
                ("solution", (task_dir / "solution").is_dir()),
            ) if not present
        ]
        if missing:
            parser.error(f"任务 {task} 四件套不完整，缺少: {', '.join(missing)}")
    check_pytest_available()
    if not args.skip_sync_check:
        check_synced()
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
    # 时间戳在本批只取一次，同名 label/task 的多次运行靠运行序号区分。
    stamp = time.strftime("%Y%m%dT%H%M%S")
    # label 只用于日志文件名：清洗非法字符并加 pid，避免带 / 的 label 建不出文件、同秒重跑互相覆盖。
    label_slug = re.sub(r"[^A-Za-z0-9._-]+", "_", args.label).strip("._") or "label"
    stdout_dir = None
    if args.capture_stdout:
        stdout_dir = args.out.parent / "stdout"
        stdout_dir.mkdir(parents=True, exist_ok=True)

    rule_hash = rule_sha256()
    records = load_records(args.out)
    new_records = []
    run_index = 0
    for task in tasks:
        for _ in range(args.runs):
            run_index += 1
            stdout_path = (
                stdout_dir / f"{label_slug}-{task}-{stamp}-{os.getpid()}-{run_index}.log" if stdout_dir else None
            )
            record = run_once(task, args.agent, args.label, args.timeout, rule_hash, args.model,
                              not args.skip_sync_check, stdout_path)
            print(json.dumps(record, ensure_ascii=False), flush=True)
            records.append(record)
            new_records.append(record)
            if args.out:
                append_record(args.out, record)

    print("\nlabel\ttask\tpassed\terrors\tmedian_added\tmedian_src\tmedian_test\tmedian_gzip\tmedian_seconds")
    groups = {}
    for r in records:
        groups.setdefault((r["label"], r["task"]), []).append(r)
    median_keys = ("added", "added_src", "added_test", "added_gzip", "seconds")
    for (label, task), rs in sorted(groups.items()):
        hashes = {r.get("rule_sha256") for r in rs}
        if len(hashes) > 1:
            print(f"Warning: {label}/{task} 混有多组 rule_sha256 {sorted(map(str, hashes))}，不可直接对比", file=sys.stderr)
        passed = sum(r.get("passed") is True for r in rs)
        errors = sum(not (type(r.get("agent_exit")) is int and r["agent_exit"] == 0) for r in rs)
        medians = (clean_median(rs, key) for key in median_keys)
        print(f"{label}\t{task}\t{passed}/{len(rs)}\t{errors}/{len(rs)}\t" + "\t".join(map(str, medians)))

    # 基线取首个有「通过 + 干净 added_src」样本的 label；可用 --baseline 显式指定。
    # 旧 JSONL 里没有 added_src 的旧标签不能当默认基线，否则整行对比全是「缺干净样本」。
    labels = []
    for r in records:
        if r["label"] not in labels:
            labels.append(r["label"])
    tasks_seen = sorted({r["task"] for r in records})
    labels_with_src = [
        label for label in labels
        if any(
            isinstance(clean_median(groups[(label, task)], "added_src", require_passed=True), (int, float))
            for task in tasks_seen if (label, task) in groups
        )
    ]
    if args.baseline is not None:
        if args.baseline not in labels:
            sys.exit(f"Error: --baseline 指定的标签不存在：{args.baseline}")
        base_label = args.baseline
    elif labels_with_src:
        base_label = labels_with_src[0]
    elif len(labels) >= 2:
        base_label = labels[0]
    else:
        base_label = None
    for label in (labels if base_label is not None else []):
        if label == base_label:
            continue
        # 两组都跑过的题才可比：避免部分试跑与全量基线混用不同分母/任务集。
        common_tasks = [
            task for task in tasks_seen
            if (base_label, task) in groups and (label, task) in groups
        ]
        if not common_tasks:
            print(f"提示：跳过对比 {label}/{base_label}：无共同任务", file=sys.stderr)
            continue
        base_pass, base_total, base_task_pass = pass_stats(groups, common_tasks, base_label)
        other_pass, other_total, other_task_pass = pass_stats(groups, common_tasks, label)
        ratios, lower, zero_base, regressed = [], 0, 0, 0
        for task in common_tasks:
            base_task_passed, base_task_runs = base_task_pass[task]
            other_task_passed, other_task_runs = other_task_pass[task]
            # 逐题按通过率比较（交叉相乘）：`--runs` 不等的快速试跑（如 3/3 对 1/1）不会被误报成通过下降。
            if base_task_runs and other_task_runs and (
                other_task_passed * base_task_runs < base_task_passed * other_task_runs
            ):
                regressed += 1
            base_src = clean_median(groups.get((base_label, task), []), "added_src", require_passed=True)
            other_src = clean_median(groups.get((label, task), []), "added_src", require_passed=True)
            if not isinstance(base_src, (int, float)) or not isinstance(other_src, (int, float)):
                continue
            # 基线为 0 时比值无意义，但「基线 0 而新规则写了代码」本身是退化信号，单独计数。
            if base_src == 0:
                zero_base += other_src > 0
                continue
            ratios.append(other_src / base_src)
            lower += other_src < base_src
        # 即使 ratios/zero_base 全空也要出行：全失败候选的通过率下降不能因无体量可比而隐身。
        median_ratio = f"{statistics.median(ratios):.2f}" if ratios else "-"
        suffix = f"\t（另有 {zero_base} 题基线 0 且新增 >0）" if zero_base else ""
        pass_field = f"\t通过 {base_pass}/{base_total}→{other_pass}/{other_total}"
        if regressed:
            pass_field += f"（通过下降 {regressed} 题）"
        common_note = f"\t（共同 {len(common_tasks)} 题）" if len(common_tasks) < len(tasks_seen) else ""
        print(
            f"对比 {label}/{base_label}\t中位比值 {median_ratio}\t更低 {lower}/{len(ratios)} 题"
            f"{suffix}{pass_field}{common_note}"
        )

    if args.fail_on_infra:
        infra = [r for r in new_records if is_infra_record(r)]
        if infra:
            names = ", ".join(f"{r['label']}/{r['task']}" for r in infra)
            print(
                f"Error: --fail-on-infra 检测到本次 {len(infra)}/{len(new_records)} 条记录存在 infra 异常：{names}",
                file=sys.stderr,
            )
            sys.exit(1)


if __name__ == "__main__":
    main()
