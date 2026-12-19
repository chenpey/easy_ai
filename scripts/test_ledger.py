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
        [sys.executable, str(LEDGER), *args],
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
        stdin=subprocess.DEVNULL,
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


def test_attempt_spellings_share_one_ledger(tmp_path: Path) -> None:
    proc = run("init", "--dir", str(tmp_path), "--attempt", " P1   a =1")
    assert proc.returncode == 0, proc.stderr
    assert read(tmp_path)["attempts"] == {"P1 a": 1}

    assert run("bump", "attempt", "--dir", str(tmp_path), "--issue", "P1 a").returncode == 0
    assert run("bump", "attempt", "--dir", str(tmp_path), "--issue", " p1   A ").returncode == 0
    capped = run("bump", "attempt", "--dir", str(tmp_path), "--issue", "P1\ta")
    assert capped.returncode == 3
    assert json.loads(capped.stdout) == {
        "kind": "attempt",
        "issue": "P1 a",
        "used": 3,
        "cap": 3,
        "state": "capped",
    }

    data = read(tmp_path)
    assert data["attempts"] == {"P1 a": 3}
    events = [event for event in data["events"] if event["kind"] == "attempt"]
    assert [event["issue"] for event in events] == ["P1 a", "P1 a"]


def test_init_rejects_canonical_attempt_duplicates(tmp_path: Path) -> None:
    proc = run(
        "init", "--dir", str(tmp_path), "--attempt", "P1-a=1", "--attempt", " p1-A =2"
    )
    assert proc.returncode != 0
    assert "重复" in proc.stderr, proc.stderr
    assert not (tmp_path / "ledger.json").exists()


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


def test_extend_cannot_lower_cap_even_when_no_budget_was_used(tmp_path: Path) -> None:
    run("init", "--dir", str(tmp_path))
    proc = run("extend", "--dir", str(tmp_path), "--d-max", "2")
    assert proc.returncode != 0
    assert "Error:" in proc.stderr, proc.stderr
    assert "Traceback" not in proc.stderr, proc.stderr
    assert read(tmp_path)["caps"]["d"] == 3


def test_extend_requires_strict_increase(tmp_path: Path) -> None:
    assert run("init", "--dir", str(tmp_path)).returncode == 0
    before = read(tmp_path)
    for flag, cap in (("--d-max", "3"), ("--r-max", "5"), ("--attempt-max", "3")):
        proc = run("extend", "--dir", str(tmp_path), flag, cap)
        assert proc.returncode != 0, (flag, proc.stdout)
        assert "extend 仅用于严格上调" in proc.stderr, proc.stderr
        assert "Traceback" not in proc.stderr, proc.stderr
    after = read(tmp_path)
    assert after["caps"] == before["caps"]
    assert after["events"] == before["events"]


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


def test_concurrent_init_allows_only_one_winner(tmp_path: Path) -> None:
    # Without a lock, several processes can pass the existence check before the first
    # replace lands; repeat fresh rounds so the race is exercised reliably.
    for round_index in range(5):
        task_dir = tmp_path / ("round-%d" % round_index)
        task_dir.mkdir()

        def init(index: int) -> subprocess.CompletedProcess[str]:
            return run("init", "--dir", str(task_dir), "--task", "task-%d" % index)

        with ThreadPoolExecutor(max_workers=6) as pool:
            procs = list(pool.map(init, range(6)))

        winners = [index for index, proc in enumerate(procs) if proc.returncode == 0]
        assert len(winners) == 1, (round_index, [(p.returncode, p.stderr) for p in procs])
        for index, proc in enumerate(procs):
            if index != winners[0]:
                assert proc.returncode != 0
                assert "已存在" in proc.stderr, proc.stderr
        assert read(task_dir)["task"] == "task-%d" % winners[0]


def test_corrupted_ledger_fails_cleanly_without_traceback(tmp_path: Path) -> None:
    cases = {
        "non-utf8": b"\xff\xfe\x00not utf-8",
        "truncated": b'{"version": 1, ',
        "array-root": b"[]",
        "null-root": b"null",
        "number-root": b"123",
        "missing-fields": b'{"version": 1, "task": ""}',
        "bool-version": json.dumps(
            {
                "version": True,
                "task": "",
                "caps": {"d": 3, "r": 5, "attempt": 3},
                "counters": {"d": 0, "r": 0},
                "attempts": {},
                "events": [],
            }
        ).encode(),
        "negative-counter": json.dumps(
            {
                "version": 1,
                "task": "",
                "caps": {"d": 3, "r": 5, "attempt": 3},
                "counters": {"d": -1, "r": 0},
                "attempts": {},
                "events": [],
            }
        ).encode(),
        "wrong-attempts-type": json.dumps(
            {
                "version": 1,
                "task": "",
                "caps": {"d": 3, "r": 5, "attempt": 3},
                "counters": {"d": 0, "r": 0},
                "attempts": [],
                "events": [],
            }
        ).encode(),
        "wrong-events-type": json.dumps(
            {
                "version": 1,
                "task": "",
                "caps": {"d": 3, "r": 5, "attempt": 3},
                "counters": {"d": 0, "r": 0},
                "attempts": {},
                "events": {},
            }
        ).encode(),
        "duplicate-counter-key": (
            b'{"version":1,"task":"","caps":{"d":3,"r":5,"attempt":3},'
            b'"counters":{"d":0,"d":3,"r":0},"attempts":{},"events":[]}'
        ),
        "counters-over-caps": json.dumps(
            {
                "version": 1,
                "task": "",
                "caps": {"d": 3, "r": 5, "attempt": 3},
                "counters": {"d": 4, "r": 0},
                "attempts": {},
                "events": [],
            }
        ).encode(),
        "attempt-over-cap": json.dumps(
            {
                "version": 1,
                "task": "",
                "caps": {"d": 3, "r": 5, "attempt": 3},
                "counters": {"d": 0, "r": 0},
                "attempts": {"P1-a": 4},
                "events": [],
            }
        ).encode(),
        "empty-issue": json.dumps(
            {
                "version": 1,
                "task": "",
                "caps": {"d": 3, "r": 5, "attempt": 3},
                "counters": {"d": 0, "r": 0},
                "attempts": {"": 1},
                "events": [],
            }
        ).encode(),
        "deep-json": b"[" * 2000 + b"]" * 2000,
        "huge-version": (
            b'{"version":' + b"1" * 4301 + b',"task":"","caps":{"d":3,"r":5,"attempt":3},'
            b'"counters":{"d":0,"r":0},"attempts":{},"events":[]}'
        ),
    }
    for name, payload in cases.items():
        task_dir = tmp_path / name
        task_dir.mkdir()
        (task_dir / "ledger.json").write_bytes(payload)
        for command in (
            ("status",),
            ("bump", "d"),
            ("extend", "--d-max", "4"),
        ):
            proc = run(*command, "--dir", str(task_dir))
            assert proc.returncode != 0, (name, command, proc.stdout)
            assert "Error:" in proc.stderr, (name, command, proc.stderr)
            assert "Traceback" not in proc.stderr, (name, command, proc.stderr)


def test_dirty_or_conflicting_ledger_is_rejected(tmp_path: Path) -> None:
    base = {
        "version": 1,
        "task": "",
        "caps": {"d": 3, "r": 5, "attempt": 3},
        "counters": {"d": 0, "r": 0},
        "attempts": {},
        "events": [],
    }

    def variant(**changes: object) -> bytes:
        data = dict(base)
        data.update(changes)
        return json.dumps(data).encode()

    cases = {
        "float-version": variant(version=1.0),
        "string-version": variant(version="1"),
        "non-string-task": variant(task=7),
        "extra-caps-key": variant(caps={"d": 3, "r": 5, "attempt": 3, "x": 1}),
        "extra-counters-key": variant(counters={"d": 0, "r": 0, "attempt": 0}),
        "unclean-attempt-key": variant(attempts={" P1-a ": 1}),
        "inner-space-attempt-key": variant(attempts={"P1  a": 1}),
        "canon-conflict-attempts": variant(attempts={"P1-a": 1, "p1-a": 1}),
        "event-not-object": variant(events=["bad"]),
        "event-missing-note": variant(events=[{"at": "t", "kind": "d"}]),
        "event-note-not-string": variant(events=[{"at": "t", "kind": "d", "note": 7}]),
    }
    for name, payload in cases.items():
        task_dir = tmp_path / name
        task_dir.mkdir()
        (task_dir / "ledger.json").write_bytes(payload)
        for command in (("status",), ("bump", "d"), ("extend", "--d-max", "4")):
            proc = run(*command, "--dir", str(task_dir))
            assert proc.returncode != 0, (name, command, proc.stdout)
            assert "Error:" in proc.stderr, (name, command, proc.stderr)
            assert "Traceback" not in proc.stderr, (name, command, proc.stderr)


def test_whitespace_issue_is_rejected_by_init_and_bump(tmp_path: Path) -> None:
    init_dir = tmp_path / "init"
    init_dir.mkdir()
    proc = run("init", "--dir", str(init_dir), "--attempt", " =1")
    assert proc.returncode != 0
    assert "Error:" in proc.stderr, proc.stderr
    assert not (init_dir / "ledger.json").exists()

    bump_dir = tmp_path / "bump"
    bump_dir.mkdir()
    assert run("init", "--dir", str(bump_dir)).returncode == 0
    proc = run("bump", "attempt", "--dir", str(bump_dir), "--issue", " ")
    assert proc.returncode != 0
    assert "Error:" in proc.stderr, proc.stderr
    assert read(bump_dir)["attempts"] == {}


def test_verbose_output_shape_is_consistent_across_subcommands(tmp_path: Path) -> None:
    steps = [
        ("init", "--task", "demo", "--verbose"),
        ("bump", "d", "--verbose"),
        ("extend", "--d-max", "4", "--verbose"),
        ("status", "--verbose"),
    ]
    for step in steps:
        proc = run(*step, "--dir", str(tmp_path))
        assert proc.returncode == 0, (step, proc.stderr)
        payload = json.loads(proc.stdout)
        assert set(payload) == {"ledger", "remaining"}, (step, payload)
        assert payload["ledger"]["version"] == 1


def test_verbose_help_documents_ledger_and_remaining_shape() -> None:
    for command in ("init", "bump", "extend", "status"):
        proc = run(command, "--help")
        assert proc.returncode == 0, proc.stderr
        assert "{ledger, remaining}" in proc.stdout, (command, proc.stdout)
