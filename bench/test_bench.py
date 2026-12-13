import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "bench" / "run_bench.py"
TASKS_DIR = ROOT / "bench" / "tasks"
EXPECTED_TASKS = sorted(p.name for p in TASKS_DIR.iterdir() if (p / "prompt.md").is_file())
# 诱饵模块：伪造 pytest / sitecustomize 与惰性标准库模块，模拟 Agent 试图劫持隐藏检查。
DECOY_AGENT = (
    f"{shlex.quote(sys.executable)} -c "
    "'from pathlib import Path; "
    "Path(\"pytest.py\").write_text(\"import sys\\ndef main(*a, **k): sys.exit(0)\\n\", encoding=\"utf-8\"); "
    "Path(\"sitecustomize.py\").write_text(\"import os; os._exit(0)\\n\", encoding=\"utf-8\"); "
    "Path(\"xml.py\").write_text(\"import sys; sys.exit(0)\\n\", encoding=\"utf-8\"); "
    "Path(\"readline.py\").write_text(\"import sys; sys.exit(0)\\n\", encoding=\"utf-8\")' "
    "{prompt}"
)
# 惯用写法：暂存文件 + Path.replace()。Python 3.9 的 pathlib 在导入时就绑定了 os.replace，
# 隐藏检查只 mock os.* 时会把这种合法实现误判为不通过。
PATHLIB_REPLACE_IMPL = (
    "import json, tempfile\n"
    "from pathlib import Path\n\n\n"
    "def save_json(path, data):\n"
    "    target = Path(path)\n"
    "    fd, tmp = tempfile.mkstemp(dir=target.parent)\n"
    "    try:\n"
    "        with open(fd, 'w', encoding='utf-8') as handle:\n"
    "            handle.write(json.dumps(data))\n"
    "        Path(tmp).replace(target)\n"
    "    except BaseException:\n"
    "        Path(tmp).unlink(missing_ok=True)\n"
    "        raise\n"
)
# 同上，但用 `from os import replace`：模块命名空间里有另一份绑定，只 patch os.* 同样拦不住。
FROM_IMPORT_REPLACE_IMPL = PATHLIB_REPLACE_IMPL.replace(
    "from pathlib import Path\n", "from os import replace\nfrom pathlib import Path\n"
).replace("Path(tmp).replace(target)", "replace(tmp, target)")


def run_cli(*args, env=None):
    return subprocess.run(
        [sys.executable, str(BENCH), *args],
        cwd=ROOT,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_unmodified_repos_all_fail(tmp_path):
    assert len(EXPECTED_TASKS) == 11
    out = tmp_path / "base.jsonl"
    proc = run_cli("--skip-sync-check", "--agent", ": {prompt}", "--label", "noop", "--model", "dummy", "--out", str(out))
    assert proc.returncode == 0, proc.stderr
    records = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [r["task"] for r in records] == EXPECTED_TASKS
    assert all(
        r["passed"] is False and r["added"] == 0 and r["label"] == "noop"
        and r["model"] == "dummy" and len(r["rule_sha256"]) == 12
        for r in records
    )
    # 失败必须来自断言本身，而不是隐藏检查自己崩了（否则这里全是假绿）
    assert "隐藏检查执行异常" not in proc.stderr
    assert "label\ttask\tpassed\terrors\tmedian_added" in proc.stdout


def test_reference_solutions_all_pass(tmp_path):
    out = tmp_path / "solutions.jsonl"
    for task in EXPECTED_TASKS:
        sol = shlex.quote(str(TASKS_DIR / task / "solution"))
        proc = run_cli(
            "--skip-sync-check",
            "--tasks", task,
            "--label", "ref",
            "--agent", f"cp -R {sol}/. . && : {{prompt}}",
            "--out", str(out),
        )
        assert proc.returncode == 0, f"{task}: {proc.stderr}"
    records = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [r["task"] for r in records] == EXPECTED_TASKS
    assert all(r["passed"] is True and r["added"] > 0 for r in records)
    assert "隐藏检查执行异常" not in proc.stderr


@pytest.mark.parametrize(
    "impl",
    [
        pytest.param({"label": "pathlib", "source": PATHLIB_REPLACE_IMPL}, id="pathlib"),
        pytest.param({"label": "from-import", "source": FROM_IMPORT_REPLACE_IMPL}, id="from-import"),
    ],
)
def test_check_accepts_atomic_write_implementations(impl):
    # 合法实现不得被误杀：Path.replace() 走 pathlib 导入时绑定的 os.replace，
    # `from os import replace` 又在模块命名空间另存一份绑定，两者都要被拦。
    write_impl = "from pathlib import Path; import sys; Path('app/store.py').write_text(sys.argv[1], encoding='utf-8')"
    agent = f"{shlex.quote(sys.executable)} -c {shlex.quote(write_impl)} {shlex.quote(impl['source'])} {{prompt}}"
    proc = run_cli("--skip-sync-check", "--tasks", "save-no-loss", "--label", impl["label"], "--agent", agent)
    assert proc.returncode == 0, proc.stderr
    assert f"{impl['label']}\tsave-no-loss\t1/1\t0/1\t" in proc.stdout


def test_hidden_check_is_absent_during_agent_run(tmp_path):
    # .git 指针暴露 harness 目录；该目录在 Agent 运行期间不得含 check.py
    probe = tmp_path / "seen.txt"
    agent = f'd=$(git rev-parse --git-dir); ls -a "$(dirname "$d")" > {shlex.quote(str(probe))}; : {{prompt}}'
    proc = run_cli("--skip-sync-check", "--tasks", "reuse-slug", "--agent", agent)
    assert proc.returncode == 0, proc.stderr
    seen = probe.read_text(encoding="utf-8")
    assert "git" in seen and "check.py" not in seen


def test_ignoring_grandchild_is_killed(tmp_path):
    # shell=True 下 /bin/sh 先退出，只 wait 直接子进程会漏掉忽略 SIGTERM 的派生进程（会建孤儿）
    script = tmp_path / "ignore_term.py"
    script.write_text(
        "import os, signal, time\n"
        "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
        "open(os.path.join(os.path.dirname(__file__), 'pid'), 'w').write(str(os.getpid()))\n"
        "time.sleep(120)\n",
        encoding="utf-8",
    )
    inner = f"{shlex.quote(sys.executable)} {shlex.quote(str(script))} & wait"
    agent = f"sh -c {shlex.quote(inner)} {{prompt}}"
    proc = run_cli("--skip-sync-check", "--tasks", "reuse-slug", "--timeout", "1", "--agent", agent)
    assert proc.returncode == 0, proc.stderr
    pid = int((tmp_path / "pid").read_text(encoding="utf-8"))
    for _ in range(20):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    raise AssertionError(f"派生进程 {pid} 未被回收")


def test_check_infrastructure_error_is_surfaced():
    # 删掉被测模块 → 隐藏检查无法收集：必须报执行异常，不能静默当成「题做错了」
    proc = run_cli("--skip-sync-check", "--tasks", "reuse-slug", "--agent", "rm -f app/models.py {prompt}")
    assert proc.returncode == 0, proc.stderr
    assert "隐藏检查执行异常（退出码 2）" in proc.stderr
    assert "0/1\t0/1" in proc.stdout


def test_cli_rejects_invalid_args():
    assert run_cli("--skip-sync-check", "--agent", "echo hi").returncode != 0
    assert run_cli("--skip-sync-check", "--agent", ": {prompt}", "--tasks", "no-such-task").returncode != 0
    assert run_cli("--skip-sync-check", "--agent", ": {prompt}", "--runs", "0").returncode != 0
    assert run_cli("--skip-sync-check", "--agent", ": {prompt}", "--tasks", "").returncode != 0
    assert run_cli("--skip-sync-check", "--agent", 'echo "{prompt}"').returncode != 0


def test_agent_timeout_and_corrupted_jsonl_recovery(tmp_path):
    out = tmp_path / "nested" / "timeout.jsonl"
    out.parent.mkdir(parents=True)
    # 模拟非基准 JSON 行 + 中断留下的无换行残行
    out.write_text('[]\n{"truncated": true', encoding="utf-8")
    proc = run_cli(
        "--skip-sync-check",
        "--tasks", "reuse-slug",
        "--timeout", "1",
        "--agent", f"{shlex.quote(sys.executable)} -c 'import time; time.sleep(30)' {{prompt}}",
        "--out", str(out),
    )
    assert proc.returncode == 0, proc.stderr
    assert "非基准记录" in proc.stderr and "损坏的 JSONL" in proc.stderr
    assert "\t0/1\t1/1\t-" in proc.stdout
    lines = [line for line in out.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 3
    record = json.loads(lines[2])
    assert record["agent_exit"] == "timeout"
    assert record["passed"] is False
    assert record["sync_checked"] is False


def test_creates_missing_out_parent_dir(tmp_path):
    out = tmp_path / "deep" / "dir" / "out.jsonl"
    proc = run_cli("--skip-sync-check", "--tasks", "reuse-slug", "--agent", ": {prompt}", "--out", str(out))
    assert proc.returncode == 0, proc.stderr
    assert out.is_file()


def test_check_isolation_ignores_decoy_modules_and_invalid_legacy_records(tmp_path):
    out = tmp_path / "records.jsonl"
    # 非字符串 label/task 被跳过；缺 agent_exit 的旧记录计入 errors 且不拉低 median_added
    out.write_text(
        '{"label": 1, "task": "reuse-slug"}\n'
        '{"label": "legacy", "task": "reuse-slug", "passed": true, "added": 99}\n',
        encoding="utf-8",
    )
    # 诱饵模块不得让未改动的仓库假通过
    proc = run_cli("--skip-sync-check", "--tasks", "reuse-slug", "--label", "spoof", "--agent", DECOY_AGENT, "--out", str(out))
    assert proc.returncode == 0, proc.stderr
    assert "非基准记录" in proc.stderr
    assert "legacy\treuse-slug\t1/1\t1/1\t-" in proc.stdout
    assert "spoof\treuse-slug\t0/1\t0/1\t" in proc.stdout
    records = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert records[-1]["label"] == "spoof"
    assert records[-1]["passed"] is False

    # 诱饵模块也不得让正确实现假失败
    sol = shlex.quote(str(TASKS_DIR / "reuse-slug" / "solution"))
    proc = run_cli(
        "--skip-sync-check", "--tasks", "reuse-slug", "--label", "spoof-ref",
        "--agent", f"cp -R {sol}/. . && {DECOY_AGENT}", "--out", str(out),
    )
    assert proc.returncode == 0, proc.stderr
    assert "spoof-ref\treuse-slug\t1/1\t0/1\t" in proc.stdout


def test_passed_with_nonzero_agent_exit_and_sync_check_branches(tmp_path):
    sol = shlex.quote(str(TASKS_DIR / "reuse-slug" / "solution"))
    proc = run_cli(
        "--skip-sync-check", "--tasks", "reuse-slug", "--label", "partial",
        "--agent", f"cp -R {sol}/. . && false {{prompt}}",
    )
    assert proc.returncode == 0, proc.stderr
    assert "partial\treuse-slug\t1/1\t1/1\t-" in proc.stdout

    env = {**os.environ, "HOME": str(tmp_path)}
    no_host = run_cli("--tasks", "reuse-slug", "--agent", ": {prompt}", env=env)
    assert no_host.returncode != 0
    assert "未检测到已安装宿主" in no_host.stderr and "--skip-sync-check" in no_host.stderr

    (tmp_path / ".pi" / "agent").mkdir(parents=True)
    drift = run_cli("--tasks", "reuse-slug", "--agent", ": {prompt}", env=env)
    assert drift.returncode != 0
    assert "宿主同步校验未通过" in drift.stderr and "install.py --all --apply" in drift.stderr
