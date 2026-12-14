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


def test_init_inherits_used_rounds_and_rejects_out_of_range(tmp_path: Path) -> None:
    proc = run("init", "--dir", str(tmp_path), "--r", "2", "--d", "1")
    assert proc.returncode == 0, proc.stderr
    data = read(tmp_path)
    assert data["counters"] == {"d": 1, "r": 2}
    assert [event["kind"] for event in data["events"]] == ["init"]

    remaining = json.loads(run("status", "--dir", str(tmp_path)).stdout)["remaining"]
    assert remaining == {"d": 2, "r": 3, "stage_review": 1, "attempt": {}}
    assert run("bump", "r", "--dir", str(tmp_path)).returncode == 0
    assert read(tmp_path)["counters"]["r"] == 3

    for bad in (("--r", "6"), ("--d", "-1")):
        other = tmp_path / bad[0].strip("-") / bad[1]
        other.mkdir(parents=True)
        rejected = run("init", "--dir", str(other), *bad)
        assert rejected.returncode != 0
        assert not (other / "ledger.json").exists()


def test_init_inherits_attempts_and_rejects_invalid(tmp_path: Path) -> None:
    proc = run("init", "--dir", str(tmp_path), "--attempt", "P1-a=2", "--attempt", "P2-b=3")
    assert proc.returncode == 0, proc.stderr
    assert read(tmp_path)["attempts"] == {"P1-a": 2, "P2-b": 3}

    remaining = json.loads(run("status", "--dir", str(tmp_path)).stdout)["remaining"]
    assert remaining["attempt"] == {"P1-a": 1, "P2-b": 0}
    assert run("bump", "attempt", "--dir", str(tmp_path), "--issue", "P2-b").returncode == 3
    assert run("bump", "attempt", "--dir", str(tmp_path), "--issue", "P1-a").returncode == 0
    assert read(tmp_path)["attempts"]["P1-a"] == 3

    for bad in (
        ("P1-a", "no-sep"),
        ("P1-a=4", "over-cap"),
        ("=1", "no-issue"),
        ("P1-a=2=3", "extra-sep"),
        ("P1-a=²", "unicode-digit"),
        ("P1-a=", "empty-count"),
        ("P1-a= 2", "space"),
    ):
        other = tmp_path / "bad" / bad[1]
        other.mkdir(parents=True)
        rejected = run("init", "--dir", str(other), "--attempt", bad[0])
        assert rejected.returncode != 0
        assert not (other / "ledger.json").exists()

    dup = tmp_path / "bad" / "dup"
    dup.mkdir(parents=True)
    rejected = run(
        "init", "--dir", str(dup), "--attempt", "P1-a=1", "--attempt", "P1-a=2"
    )
    assert rejected.returncode != 0
    assert not (dup / "ledger.json").exists()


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


def test_status_verbose_keeps_remaining_and_event_history(tmp_path: Path) -> None:
    run("init", "--dir", str(tmp_path))
    run("bump", "r", "--dir", str(tmp_path))

    verbose = run("status", "--dir", str(tmp_path), "--verbose")
    assert verbose.returncode == 0
    payload = json.loads(verbose.stdout)
    assert payload["remaining"]["r"] == 4
    assert [event["kind"] for event in payload["ledger"]["events"]] == ["r"]

    compact = run("status", "--dir", str(tmp_path))
    assert json.loads(compact.stdout)["remaining"]["r"] == 4
    assert len(compact.stdout) < len(verbose.stdout)
