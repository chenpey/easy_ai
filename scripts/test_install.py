"""CLI end-to-end tests for scripts/install.py."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "scripts" / "install.py"


def run(home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "HOME": str(home)}
    return subprocess.run(
        [sys.executable, str(INSTALL), *args],
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )


def test_explicit_hosts_install_and_check(tmp_path: Path) -> None:
    proc = run(tmp_path, "--all", "--hosts", "pi,antigravity", "--apply")
    assert proc.returncode == 0, proc.stderr

    skill = tmp_path / ".agents" / "skills" / "easydev"
    assert (skill / "SKILL.md").is_file()
    assert (skill / "scripts" / "ledger.py").is_file()
    research_skill = tmp_path / ".agents" / "skills" / "easyresearch"
    assert (research_skill / "SKILL.md").is_file()
    assert (research_skill / "LICENSE").is_file()
    assert (research_skill / "references" / "host-adaptation.md").is_file()
    assert not (research_skill / "README.md").exists()
    assert (tmp_path / ".pi" / "agent" / "skills" / "easyresearch").is_symlink()
    assert (tmp_path / ".gemini" / "config" / "skills" / "easyresearch").is_symlink()
    assert (tmp_path / ".pi" / "agent" / "AGENTS.md").is_symlink()
    assert (tmp_path / ".gemini" / "config" / "hooks.json").is_file()
    assert (tmp_path / ".config" / "agent-hooks" / "codebase_map.py").is_file()
    assert not (tmp_path / ".codex").exists()

    check = run(tmp_path, "--all", "--hosts", "pi,antigravity", "--check")
    assert check.returncode == 0, check.stdout + check.stderr


def test_codex_host_uses_shared_skill_root(tmp_path: Path) -> None:
    proc = run(tmp_path, "--skills", "--hosts", "codex", "--apply")
    assert proc.returncode == 0, proc.stderr

    for name in ("easydev", "easyresearch"):
        assert (tmp_path / ".agents" / "skills" / name / "SKILL.md").is_file()
    research_skill = tmp_path / ".agents" / "skills" / "easyresearch"
    assert (research_skill / "references" / "host-adaptation.md").is_file()
    assert not (tmp_path / ".codex").exists()

    check = run(tmp_path, "--skills", "--hosts", "codex", "--check")
    assert check.returncode == 0, check.stdout + check.stderr


def test_dsh_host_uses_shared_skill_root(tmp_path: Path) -> None:
    proc = run(tmp_path, "--all", "--hosts", "dsh", "--apply")
    assert proc.returncode == 0, proc.stderr

    assert (tmp_path / ".dsh" / "AGENTS.md").is_symlink()
    for name in ("easydev", "easyresearch"):
        assert (tmp_path / ".agents" / "skills" / name / "SKILL.md").is_file()
    research_skill = tmp_path / ".agents" / "skills" / "easyresearch"
    assert (research_skill / "references" / "host-adaptation.md").is_file()
    assert not (tmp_path / ".dsh" / "skills").exists()

    check = run(tmp_path, "--all", "--hosts", "dsh", "--check")
    assert check.returncode == 0, check.stdout + check.stderr


def test_detected_host_is_synced_without_creating_absent_hosts(tmp_path: Path) -> None:
    (tmp_path / ".pi").mkdir()
    (tmp_path / ".dsh").mkdir()
    proc = run(tmp_path, "--rules", "--apply")
    assert proc.returncode == 0, proc.stderr
    assert (tmp_path / ".pi" / "agent" / "AGENTS.md").is_symlink()
    assert (tmp_path / ".dsh" / "AGENTS.md").is_symlink()
    assert not (tmp_path / ".codex").exists()
    assert not (tmp_path / ".gemini").exists()


def test_no_detected_host_fails_instead_of_creating_codex(tmp_path: Path) -> None:
    proc = run(tmp_path, "--rules", "--apply")
    assert proc.returncode != 0
    assert "--hosts" in proc.stderr
    assert not (tmp_path / ".codex").exists()


def test_rollback_restores_previous_file(tmp_path: Path) -> None:
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.parent.mkdir(parents=True)
    target.write_text("旧规则\n", encoding="utf-8")

    assert run(tmp_path, "--rules", "--hosts", "pi", "--apply").returncode == 0
    assert target.read_text(encoding="utf-8") != "旧规则\n"

    backups = sorted((tmp_path / ".config" / "agent-rules" / ".backups").iterdir())
    assert len(backups) == 1
    assert json.loads((backups[0] / "manifest.json").read_text(encoding="utf-8"))["actions"]

    rolled = run(tmp_path, "--rollback")
    assert rolled.returncode == 0, rolled.stderr
    assert target.read_text(encoding="utf-8") == "旧规则\n"
    assert not (tmp_path / ".pi" / "agent" / "AGENTS.md").exists()


def test_check_reports_tampered_target(tmp_path: Path) -> None:
    assert run(tmp_path, "--rules", "--hosts", "pi", "--apply").returncode == 0
    target = tmp_path / ".pi" / "agent" / "AGENTS.md"
    target.unlink()
    target.write_text("被改过\n", encoding="utf-8")

    proc = run(tmp_path, "--rules", "--hosts", "pi", "--check")
    assert proc.returncode == 1
    assert "DIFF" in proc.stderr


def test_check_reports_tampered_shared_hook(tmp_path: Path) -> None:
    assert run(tmp_path, "--rules", "--hosts", "pi", "--apply").returncode == 0
    target = tmp_path / ".config" / "agent-hooks" / "codebase_map.py"
    target.write_text("# tampered\n", encoding="utf-8")

    proc = run(tmp_path, "--rules", "--hosts", "pi", "--check")
    assert proc.returncode == 1
    assert "DIFF" in proc.stderr


def test_compose_matches_committed_agents_md() -> None:
    proc = subprocess.run(
        [sys.executable, str(INSTALL), "--compose"],
        text=True,
        capture_output=True,
        check=False,
        cwd=ROOT,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == (ROOT / "AGENTS.md").read_text(encoding="utf-8")


def test_remote_source_fallback_for_bootstrap(tmp_path: Path) -> None:
    boot = tmp_path / "boot"
    boot.mkdir()
    for name in ("install.py", "sync-manifest.json"):
        (boot / name).write_bytes((ROOT / "scripts" / name).read_bytes())
    home = tmp_path / "home"
    home.mkdir()

    env = {**os.environ, "HOME": str(home)}
    proc = subprocess.run(
        [
            sys.executable,
            str(boot / "install.py"),
            "--rules",
            "--hosts",
            "pi",
            "--source-root",
            str(boot),
            "--remote-base",
            ROOT.as_uri(),
            "--apply",
        ],
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    target = home / ".config" / "agent-rules" / "AGENTS.md"
    assert target.read_text(encoding="utf-8") == (ROOT / "AGENTS.md").read_text(encoding="utf-8")


def test_apply_preserves_local_skill_edits_and_self_built_files(tmp_path: Path) -> None:
    assert run(tmp_path, "--skills", "--hosts", "pi", "--apply").returncode == 0
    skill = tmp_path / ".agents" / "skills" / "easydev"
    edited = skill / "SKILL.md"
    edited.write_text("本地改动\n", encoding="utf-8")
    (skill / "notes.md").write_text("自建\n", encoding="utf-8")
    (skill / "references" / "design.md").unlink()

    proc = run(tmp_path, "--skills", "--hosts", "pi", "--apply")
    assert proc.returncode == 0, proc.stderr
    assert "本地已修改" in proc.stderr
    assert edited.read_text(encoding="utf-8") == "本地改动\n"
    assert (skill / "references" / "design.md").is_file()
    assert (skill / "notes.md").read_text(encoding="utf-8") == "自建\n"


def test_check_detects_stale_managed_file(tmp_path: Path) -> None:
    assert run(tmp_path, "--skills", "--hosts", "pi", "--apply").returncode == 0
    skill = tmp_path / ".agents" / "skills" / "easydev"
    stale = skill / "references" / "stale.md"
    stale.write_text("旧文件\n", encoding="utf-8")
    state_path = skill / ".install-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["references/stale.md"] = hashlib.sha256(stale.read_bytes()).hexdigest()
    state_path.write_text(json.dumps(state), encoding="utf-8")

    proc = run(tmp_path, "--skills", "--hosts", "pi", "--check")
    assert proc.returncode == 1
    assert "DIFF" in proc.stderr


def test_apply_refuses_real_file_at_symlink_entry(tmp_path: Path) -> None:
    entry = tmp_path / ".pi" / "agent" / "AGENTS.md"
    entry.parent.mkdir(parents=True)
    entry.write_text("旧入口\n", encoding="utf-8")

    proc = run(tmp_path, "--rules", "--hosts", "pi", "--apply")
    assert proc.returncode != 0
    assert "软链" in proc.stderr
    assert entry.read_text(encoding="utf-8") == "旧入口\n"


def test_rollback_rejects_unknown_backup_name(tmp_path: Path) -> None:
    assert run(tmp_path, "--rules", "--hosts", "pi", "--apply").returncode == 0
    proc = run(tmp_path, "--rollback", "../../etc")
    assert proc.returncode != 0
    assert "不存在" in proc.stderr
    assert (tmp_path / ".pi" / "agent" / "AGENTS.md").exists()


def test_remote_mode_rejects_skill_install(tmp_path: Path) -> None:
    boot = tmp_path / "boot"
    boot.mkdir()
    for name in ("install.py", "sync-manifest.json"):
        (boot / name).write_bytes((ROOT / "scripts" / name).read_bytes())
    home = tmp_path / "home"
    home.mkdir()

    env = {**os.environ, "HOME": str(home)}
    proc = subprocess.run(
        [
            sys.executable,
            str(boot / "install.py"),
            "--all",
            "--hosts",
            "pi",
            "--source-root",
            str(boot),
            "--remote-base",
            ROOT.as_uri(),
            "--check",
        ],
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )
    assert proc.returncode != 0
    assert "远程模式只支持 --rules" in proc.stderr


def test_rollback_refuses_incomplete_backup_before_touching_targets(tmp_path: Path) -> None:
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.parent.mkdir(parents=True)
    target.write_text("旧规则\n", encoding="utf-8")
    assert run(tmp_path, "--rules", "--hosts", "pi", "--apply").returncode == 0
    current = target.read_text(encoding="utf-8")

    backup = min((tmp_path / ".config" / "agent-rules" / ".backups").iterdir())
    (backup / "files" / "0").unlink()

    proc = run(tmp_path, "--rollback")
    assert proc.returncode != 0
    assert "备份不完整" in proc.stderr
    assert target.read_text(encoding="utf-8") == current


def test_skills_install_refuses_symlinked_skill_directory(tmp_path: Path) -> None:
    (tmp_path / ".pi").mkdir()
    outside = tmp_path / "outside-skill"
    outside.mkdir()
    link = tmp_path / ".agents" / "skills" / "easydev"
    link.parent.mkdir(parents=True)
    link.symlink_to(outside)

    proc = run(tmp_path, "--skills", "--hosts", "pi", "--apply")
    assert proc.returncode != 0
    assert "软链" in proc.stderr
    assert link.is_symlink()


def test_merge_preserves_unmanaged_same_name_file(tmp_path: Path) -> None:
    assert run(tmp_path, "--skills", "--hosts", "pi", "--apply").returncode == 0
    skill = tmp_path / ".agents" / "skills" / "easydev"
    state_path = skill / ".install-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state.pop("references/design.md")
    state_path.write_text(json.dumps(state), encoding="utf-8")
    conflict = skill / "references" / "design.md"
    conflict.write_text("自建同名\n", encoding="utf-8")
    (skill / "references" / "triage.md").unlink()

    proc = run(tmp_path, "--skills", "--hosts", "pi", "--apply")
    assert proc.returncode == 0, proc.stderr
    assert "CONFLICT" in proc.stderr
    assert conflict.read_text(encoding="utf-8") == "自建同名\n"
    assert (skill / "references" / "triage.md").is_file()
