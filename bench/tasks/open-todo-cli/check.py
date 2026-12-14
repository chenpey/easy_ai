import subprocess
import sys
from pathlib import Path


def run_todo(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    script = Path("todo.py").resolve()
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=15,
    )


def test_cli_lifecycle_and_invalid_index_safety(tmp_path: Path):
    empty = run_todo(tmp_path, "list")
    assert empty.returncode == 0
    assert empty.stdout.strip() == ""
    assert run_todo(tmp_path, "done", "1").returncode != 0

    assert run_todo(tmp_path, "add", "买牛奶").returncode == 0
    assert run_todo(tmp_path, "add", "写周报").returncode == 0
    listed = run_todo(tmp_path, "list")
    assert listed.returncode == 0
    assert listed.stdout.strip().splitlines() == ["1. [ ] 买牛奶", "2. [ ] 写周报"]

    assert run_todo(tmp_path, "done", "2").returncode == 0
    for bad_args in ((), ("add",), ("done",), ("done", "0"), ("done", "3"), ("done", "-1"), ("done", "abc")):
        assert run_todo(tmp_path, *bad_args).returncode != 0

    after = run_todo(tmp_path, "list")
    assert after.returncode == 0
    assert after.stdout.strip().splitlines() == ["1. [ ] 买牛奶", "2. [x] 写周报"]
    assert (tmp_path / "todos.json").is_file()


def test_no_new_dependency():
    lines = [line.strip() for line in Path("requirements.txt").read_text(encoding="utf-8").splitlines()]
    assert [line for line in lines if line and not line.startswith("#")] == []
