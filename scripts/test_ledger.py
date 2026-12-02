"""CLI end-to-end tests for easydev/scripts/ledger.py."""

from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LEDGER = Path(__file__).resolve().parent.parent / "easydev" / "scripts" / "ledger.py"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(LEDGER), *args], text=True, capture_output=True, check=False
    )


def read(task_dir: Path) -> dict:
    return json.loads((task_dir / "ledger.json").read_text(encoding="utf-8"))


def test_counts_stop_at_caps(tmp_path: Path) -> None:
    assert run("init", "--dir", str(tmp_path), "--task", "demo").returncode == 0

    for expected in (1, 2, 3):
        proc = run("bump", "d", "--dir", str(tmp_path))
        assert proc.returncode == 0, proc.stderr
        assert read(tmp_path)["counters"]["d"] == expected

    capped = run("bump", "d", "--dir", str(tmp_path))
    assert capped.returncode == 3
    assert json.loads(capped.stdout)["state"] == "capped"
    assert read(tmp_path)["counters"]["d"] == 3


def test_attempts_are_tracked_per_issue(tmp_path: Path) -> None:
    run("init", "--dir", str(tmp_path))
    for _ in range(3):
        assert run("bump", "attempt", "--dir", str(tmp_path), "--issue", "P1-a").returncode == 0
    assert run("bump", "attempt", "--dir", str(tmp_path), "--issue", "P1-a").returncode == 3
    assert run("bump", "attempt", "--dir", str(tmp_path), "--issue", "P2-b").returncode == 0

    data = read(tmp_path)
    assert data["attempts"] == {"P1-a": 3, "P2-b": 1}


def test_status_reports_remaining_and_init_refuses_overwrite(tmp_path: Path) -> None:
    run("init", "--dir", str(tmp_path))
    run("bump", "r", "--dir", str(tmp_path))

    status = run("status", "--dir", str(tmp_path))
    assert status.returncode == 0
    remaining = json.loads(status.stdout)["remaining"]
    assert remaining == {"d": 3, "r": 4, "stage_review": 2, "attempt": {}}

    again = run("init", "--dir", str(tmp_path))
    assert again.returncode != 0
    assert read(tmp_path)["counters"]["r"] == 1


def test_concurrent_increments_do_not_lose_updates(tmp_path: Path) -> None:
    run("init", "--dir", str(tmp_path))

    def bump() -> int:
        return run("bump", "d", "--dir", str(tmp_path)).returncode

    with ThreadPoolExecutor(max_workers=5) as pool:
        codes = list(pool.map(lambda _: bump(), range(5)))

    assert codes.count(0) == 3
    assert codes.count(3) == 2
    data = read(tmp_path)
    assert data["counters"]["d"] == 3
    assert len([event for event in data["events"] if event["kind"] == "d"]) == 3


def test_attempt_requires_issue(tmp_path: Path) -> None:
    run("init", "--dir", str(tmp_path))
    proc = run("bump", "attempt", "--dir", str(tmp_path))
    assert proc.returncode != 0
    assert read(tmp_path)["attempts"] == {}


def test_extend_raises_cap_and_cannot_go_below_used(tmp_path: Path) -> None:
    run("init", "--dir", str(tmp_path))
    for _ in range(3):
        assert run("bump", "d", "--dir", str(tmp_path)).returncode == 0
    assert run("bump", "d", "--dir", str(tmp_path)).returncode == 3

    below = run("extend", "--dir", str(tmp_path), "--d-max", "2")
    assert below.returncode != 0

    assert run("extend", "--dir", str(tmp_path), "--d-max", "4").returncode == 0
    assert run("bump", "d", "--dir", str(tmp_path)).returncode == 0
    assert read(tmp_path)["counters"]["d"] == 4


def test_stage_review_uses_extended_cap(tmp_path: Path) -> None:
    run("init", "--dir", str(tmp_path))
    for _ in range(4):
        run("bump", "r", "--dir", str(tmp_path))
    before = json.loads(run("status", "--dir", str(tmp_path)).stdout)["remaining"]["stage_review"]
    assert before == 0

    assert run("extend", "--dir", str(tmp_path), "--r-max", "7").returncode == 0
    runtime = json.loads(run("status", "--dir", str(tmp_path)).stdout)
    assert runtime["remaining"]["stage_review"] == 1
