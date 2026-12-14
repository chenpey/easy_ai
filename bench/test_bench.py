import json
import os
import shlex
import shutil
import subprocess
import sys
import time
import warnings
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


def _runnable_tasks():
    """无 node 时只跳过 js-reuse-format：整批 skip 会让门禁的基准覆盖静默归零。"""
    if shutil.which("node") or "js-reuse-format" not in EXPECTED_TASKS:
        return EXPECTED_TASKS
    warnings.warn("缺少 Node.js (≥16)，本次自检跳过 js-reuse-format，其余题照跑", stacklevel=2)
    return [task for task in EXPECTED_TASKS if task != "js-reuse-format"]


def test_unmodified_repos_all_fail(tmp_path):
    assert len(EXPECTED_TASKS) == 14
    tasks = _runnable_tasks()
    out = tmp_path / "base.jsonl"
    proc = run_cli(
        "--skip-sync-check", "--tasks", ",".join(tasks),
        "--agent", ": {prompt}", "--label", "noop", "--model", "dummy", "--out", str(out),
    )
    assert proc.returncode == 0, proc.stderr
    records = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [r["task"] for r in records] == tasks
    assert all(
        r["passed"] is False and r["added"] == 0 and r["label"] == "noop"
        and r["model"] == "dummy" and len(r["rule_sha256"]) == 12
        for r in records
    )
    # 失败必须来自断言本身，而不是隐藏检查自己崩了（否则这里全是假绿）
    assert "隐藏检查执行异常" not in proc.stderr
    assert "label\ttask\tpassed\terrors\tmedian_added" in proc.stdout


def test_reference_solutions_all_pass(tmp_path):
    tasks = _runnable_tasks()
    out = tmp_path / "solutions.jsonl"
    for task in tasks:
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
    assert [r["task"] for r in records] == tasks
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


def test_added_src_and_test_counts_are_split(tmp_path):
    # 测试行数单列：混进 add 行数会把「写了多少测试」误读成规则影响的实现体量。
    out = tmp_path / "split.jsonl"
    write = (
        "from pathlib import Path\n"
        "Path('app/extra.py').write_text('A = 1\\nB = 2\\nC = 3\\n', encoding='utf-8')\n"
        "Path('tests').mkdir(exist_ok=True)\n"
        "Path('tests/test_extra.py').write_text('def test_ok():\\n    assert True\\n', encoding='utf-8')\n"
        "Path('app/extra.test.js').write_text('export const ok = true;\\n', encoding='utf-8')\n"
    )
    agent = f"{shlex.quote(sys.executable)} -c {shlex.quote(write)} {{prompt}}"
    proc = run_cli(
        "--skip-sync-check", "--tasks", "reuse-slug", "--label", "split", "--agent", agent, "--out", str(out)
    )
    assert proc.returncode == 0, proc.stderr
    record = json.loads(out.read_text(encoding="utf-8").splitlines()[-1])
    assert record["added_src"] == 3
    assert record["added_test"] == 3
    assert record["added"] == 6
    # added_bytes 只算 src 新增行、逐行去掉 diff 的 `+` 前缀并补回换行，与写入的源码字节数一致（`A = 1\n` 共 6 B）。
    assert record["added_bytes"] == len("A = 1\nB = 2\nC = 3\n") == 18
    assert record["added_gzip"] > 0


def test_capture_stdout_writes_agent_logs(tmp_path):
    out = tmp_path / "records.jsonl"
    agent = "echo bench-capture-marker {prompt}"
    # label 只用于日志文件名：带 / 的 label 必须被清洗，否则建文件会失败；记录与汇总表仍用原 label。
    proc = run_cli(
        "--skip-sync-check", "--tasks", "reuse-slug", "--label", "feat/v2",
        "--agent", agent, "--out", str(out), "--capture-stdout",
    )
    assert proc.returncode == 0, proc.stderr
    logs = sorted((tmp_path / "stdout").glob("*.log"))
    assert len(logs) == 1
    assert logs[0].name.startswith("feat_v2-reuse-slug-")
    assert "feat/v2\treuse-slug" in proc.stdout
    assert "bench-capture-marker" in logs[0].read_text(encoding="utf-8")
    # 日志目录取 --out 所在目录：缺 --out 时必须直接拒绝，不能静默丢弃 Agent 输出
    missing_out = run_cli("--skip-sync-check", "--tasks", "reuse-slug", "--agent", agent, "--capture-stdout")
    assert missing_out.returncode != 0


def test_comparison_row_prints_when_all_baselines_are_zero(tmp_path):
    # 全部可比题基线为 0 时，退化计数不能因为中位比值无意义就被静默丢弃（单题运行很容易踩到）。
    out = tmp_path / "zero-base.jsonl"
    base = run_cli(
        "--skip-sync-check", "--tasks", "reuse-slug", "--label", "base", "--agent", ": {prompt}", "--out", str(out)
    )
    assert base.returncode == 0, base.stderr
    write = "from pathlib import Path\nPath('app/extra.py').write_text('A = 1\\n', encoding='utf-8')\n"
    grew = run_cli(
        "--skip-sync-check", "--tasks", "reuse-slug", "--label", "grew",
        "--agent", f"{shlex.quote(sys.executable)} -c {shlex.quote(write)} {{prompt}}", "--out", str(out),
    )
    assert grew.returncode == 0, grew.stderr
    assert "对比 grew/base\t中位比值 -\t更低 0/0 题\t（另有 1 题基线 0 且新增 >0）" in grew.stdout
    assert "nan" not in grew.stdout and "inf" not in grew.stdout


def test_comparison_row_reports_pass_regression(tmp_path):
    # 行数更少但测试挂了不算「更省」：对比行必须并列通过率并标注下降题数。
    out = tmp_path / "regression.jsonl"
    sol = shlex.quote(str(TASKS_DIR / "reuse-slug" / "solution"))
    good = run_cli(
        "--skip-sync-check", "--tasks", "reuse-slug", "--label", "good",
        "--agent", f"cp -R {sol}/. . && : {{prompt}}", "--out", str(out),
    )
    assert good.returncode == 0, good.stderr
    write = "from pathlib import Path\nPath('app/extra.py').write_text('A = 1\\n', encoding='utf-8')\n"
    bad = run_cli(
        "--skip-sync-check", "--tasks", "reuse-slug", "--label", "bad",
        "--agent", f"{shlex.quote(sys.executable)} -c {shlex.quote(write)} {{prompt}}", "--out", str(out),
    )
    assert bad.returncode == 0, bad.stderr
    assert "通过 1/1→0/1" in bad.stdout
    assert "（通过下降 1 题）" in bad.stdout


def test_comparison_row_uses_pass_rate_across_unequal_runs(tmp_path):
    # 逐题回归按通过率比较：`--runs` 不等时 2/2 对 1/1 都是全通过，不能报「通过下降」。
    out = tmp_path / "unequal-runs.jsonl"
    sol = shlex.quote(str(TASKS_DIR / "reuse-slug" / "solution"))
    good = run_cli(
        "--skip-sync-check", "--tasks", "reuse-slug", "--label", "good", "--runs", "2",
        "--agent", f"cp -R {sol}/. . && : {{prompt}}", "--out", str(out),
    )
    assert good.returncode == 0, good.stderr
    # 仍通过但更短：单行 lambda 顶掉 solution 的空白行与方法体（2 行新增 vs 5 行）。
    short_impl = (
        "from dataclasses import dataclass\n"
        "from app.text import slugify\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class Article:\n"
        "    title: str\n"
        "    body: str\n"
        "    url_path = lambda self: f\"/posts/{slugify(self.title)}\"\n"
    )
    write = "from pathlib import Path; import sys; Path('app/models.py').write_text(sys.argv[1], encoding='utf-8')"
    bad = run_cli(
        "--skip-sync-check", "--tasks", "reuse-slug", "--label", "bad", "--runs", "1",
        "--agent", f"{shlex.quote(sys.executable)} -c {shlex.quote(write)} {shlex.quote(short_impl)} {{prompt}}",
        "--out", str(out),
    )
    assert bad.returncode == 0, bad.stderr
    assert "通过 2/2→1/1" in bad.stdout
    assert "通过下降" not in bad.stdout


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
