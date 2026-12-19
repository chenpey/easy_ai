"""CLI end-to-end tests for scripts/install.py (DSH-only)."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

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


def test_manifest_is_dsh_only() -> None:
    manifest = json.loads((ROOT / "scripts" / "sync-manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == 2
    rules = manifest["rules"]
    assert rules["compose"]["entry"] == "~/.dsh/AGENTS.md"
    assert "hosts" not in rules
    for spec in manifest["skills"].values():
        assert "links" not in spec
    assert manifest["skills"]["easyresearch"]["include"] == ["SKILL.md", "LICENSE"]


def test_all_install_and_check(tmp_path: Path) -> None:
    proc = run(tmp_path, "--all", "--apply")
    assert proc.returncode == 0, proc.stderr

    entry = tmp_path / ".dsh" / "AGENTS.md"
    assert entry.is_symlink()
    assert os.readlink(entry) == str(tmp_path / ".config" / "agent-rules" / "AGENTS.md")
    assert entry.read_text(encoding="utf-8") == (ROOT / "AGENTS.md").read_text(encoding="utf-8")

    skill = tmp_path / ".agents" / "skills" / "easydev"
    for name in ("SKILL.md", "scripts/ledger.py", "references/standalone.md", "references/role-dev.md"):
        assert (skill / name).is_file(), name
    research_skill = tmp_path / ".agents" / "skills" / "easyresearch"
    assert (research_skill / "SKILL.md").is_file()
    assert (research_skill / "LICENSE").is_file()
    assert not (research_skill / "references").exists()
    assert (tmp_path / ".config" / "agent-hooks" / "codebase_map.py").is_file()
    for host_dir in (".pi", ".codex", ".gemini"):
        assert not (tmp_path / host_dir).exists()

    check = run(tmp_path, "--all", "--check")
    assert check.returncode == 0, check.stdout + check.stderr


def test_hosts_flag_is_gone(tmp_path: Path) -> None:
    proc = run(tmp_path, "--all", "--hosts", "dsh", "--check")
    assert proc.returncode == 2
    assert "unrecognized arguments" in proc.stderr
    assert not (tmp_path / ".dsh").exists()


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
    assert (home / ".dsh" / "AGENTS.md").is_symlink()


def test_rollback_restores_previous_file(tmp_path: Path) -> None:
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.parent.mkdir(parents=True)
    target.write_text("旧规则\n", encoding="utf-8")

    assert run(tmp_path, "--rules", "--apply").returncode == 0
    assert target.read_text(encoding="utf-8") != "旧规则\n"
    assert (tmp_path / ".dsh" / "AGENTS.md").is_symlink()

    backups = sorted((tmp_path / ".config" / "agent-rules" / ".backups").iterdir())
    assert len(backups) == 1
    assert json.loads((backups[0] / "manifest.json").read_text(encoding="utf-8"))["actions"]

    rolled = run(tmp_path, "--rollback")
    assert rolled.returncode == 0, rolled.stderr
    assert target.read_text(encoding="utf-8") == "旧规则\n"
    assert not (tmp_path / ".dsh" / "AGENTS.md").exists()


def test_check_reports_tampered_target(tmp_path: Path) -> None:
    assert run(tmp_path, "--rules", "--apply").returncode == 0
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.write_text("被改过\n", encoding="utf-8")

    proc = run(tmp_path, "--rules", "--check")
    assert proc.returncode == 1
    assert "DIFF" in proc.stderr


def test_check_reports_tampered_shared_hook(tmp_path: Path) -> None:
    assert run(tmp_path, "--rules", "--apply").returncode == 0
    target = tmp_path / ".config" / "agent-hooks" / "codebase_map.py"
    target.write_text("# tampered\n", encoding="utf-8")

    proc = run(tmp_path, "--rules", "--check")
    assert proc.returncode == 1
    assert "DIFF" in proc.stderr


def test_apply_preserves_local_skill_edits_and_self_built_files(tmp_path: Path) -> None:
    assert run(tmp_path, "--skills", "--apply").returncode == 0
    skill = tmp_path / ".agents" / "skills" / "easydev"
    edited = skill / "SKILL.md"
    edited.write_text("本地改动\n", encoding="utf-8")
    (skill / "notes.md").write_text("自建\n", encoding="utf-8")
    (skill / "references" / "design.md").unlink()

    proc = run(tmp_path, "--skills", "--apply")
    assert proc.returncode == 0, proc.stderr
    assert "本地已修改" in proc.stderr
    assert edited.read_text(encoding="utf-8") == "本地改动\n"
    assert (skill / "references" / "design.md").is_file()
    assert (skill / "notes.md").read_text(encoding="utf-8") == "自建\n"


def test_check_detects_stale_managed_file(tmp_path: Path) -> None:
    assert run(tmp_path, "--skills", "--apply").returncode == 0
    skill = tmp_path / ".agents" / "skills" / "easydev"
    stale = skill / "references" / "stale.md"
    stale.write_text("旧文件\n", encoding="utf-8")
    state_path = skill / ".install-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["references/stale.md"] = hashlib.sha256(stale.read_bytes()).hexdigest()
    state_path.write_text(json.dumps(state), encoding="utf-8")

    proc = run(tmp_path, "--skills", "--check")
    assert proc.returncode == 1
    assert "DIFF" in proc.stderr


def test_apply_prunes_emptied_managed_directory(tmp_path: Path) -> None:
    assert run(tmp_path, "--skills", "--apply").returncode == 0
    skill = tmp_path / ".agents" / "skills" / "easyresearch"
    legacy = skill / "references" / "host-adaptation.md"
    legacy.parent.mkdir(parents=True)
    legacy.write_text("旧宿主适配\n", encoding="utf-8")
    state_path = skill / ".install-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["references/host-adaptation.md"] = hashlib.sha256(legacy.read_bytes()).hexdigest()
    state_path.write_text(json.dumps(state), encoding="utf-8")

    proc = run(tmp_path, "--skills", "--apply")
    assert proc.returncode == 0, proc.stderr
    assert not legacy.exists()
    assert not legacy.parent.exists()


def test_check_reports_tampered_rule_entry(tmp_path: Path) -> None:
    assert run(tmp_path, "--all", "--apply").returncode == 0
    entry = tmp_path / ".dsh" / "AGENTS.md"
    entry.unlink()
    entry.write_text("被替换的入口\n", encoding="utf-8")

    proc = run(tmp_path, "--all", "--check")
    assert proc.returncode == 1
    assert "DIFF" in proc.stderr
    assert ".dsh/AGENTS.md" in proc.stderr


def test_apply_refuses_real_file_at_symlink_entry(tmp_path: Path) -> None:
    entry = tmp_path / ".dsh" / "AGENTS.md"
    entry.parent.mkdir(parents=True)
    entry.write_text("旧入口\n", encoding="utf-8")

    proc = run(tmp_path, "--rules", "--apply")
    assert proc.returncode != 0
    assert "软链" in proc.stderr
    assert entry.read_text(encoding="utf-8") == "旧入口\n"


def test_rollback_rejects_unknown_backup_name(tmp_path: Path) -> None:
    assert run(tmp_path, "--rules", "--apply").returncode == 0
    proc = run(tmp_path, "--rollback", "../../etc")
    assert proc.returncode != 0
    assert "不存在" in proc.stderr
    assert (tmp_path / ".dsh" / "AGENTS.md").exists()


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
    assert run(tmp_path, "--rules", "--apply").returncode == 0
    current = target.read_text(encoding="utf-8")

    backup = min((tmp_path / ".config" / "agent-rules" / ".backups").iterdir())
    (backup / "files" / "0").unlink()

    proc = run(tmp_path, "--rollback")
    assert proc.returncode != 0
    assert "备份不完整" in proc.stderr
    assert target.read_text(encoding="utf-8") == current


def test_skills_install_refuses_symlinked_skill_directory(tmp_path: Path) -> None:
    outside = tmp_path / "outside-skill"
    outside.mkdir()
    link = tmp_path / ".agents" / "skills" / "easydev"
    link.parent.mkdir(parents=True)
    link.symlink_to(outside)

    proc = run(tmp_path, "--skills", "--apply")
    assert proc.returncode != 0
    assert "软链" in proc.stderr
    assert link.is_symlink()


def test_merge_preserves_unmanaged_same_name_file(tmp_path: Path) -> None:
    assert run(tmp_path, "--skills", "--apply").returncode == 0
    skill = tmp_path / ".agents" / "skills" / "easydev"
    state_path = skill / ".install-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state.pop("references/design.md")
    state_path.write_text(json.dumps(state), encoding="utf-8")
    conflict = skill / "references" / "design.md"
    conflict.write_text("自建同名\n", encoding="utf-8")
    (skill / "references" / "triage.md").unlink()

    proc = run(tmp_path, "--skills", "--apply")
    assert proc.returncode == 0, proc.stderr
    assert "CONFLICT" in proc.stderr
    assert conflict.read_text(encoding="utf-8") == "自建同名\n"
    assert (skill / "references" / "triage.md").is_file()


def test_skills_install_runtime_fileset_contract(tmp_path: Path) -> None:
    previous_umask = os.umask(0o022)
    try:
        proc = run(tmp_path, "--skills", "--apply")
    finally:
        os.umask(previous_umask)
    assert proc.returncode == 0, proc.stderr

    skills = tmp_path / ".agents" / "skills"
    easydev = skills / "easydev"
    easyagy = skills / "easyagy"
    easyresearch = skills / "easyresearch"

    for name in ("SKILL.md", "scripts/ledger.py", "references/standalone.md", "references/role-dev.md"):
        assert (easydev / name).is_file(), name
    source_refs = sorted(p.name for p in (ROOT / "easydev" / "references").glob("*.md"))
    installed_refs = sorted(p.name for p in (easydev / "references").glob("*.md"))
    assert installed_refs == source_refs
    assert "name: easydev" in (easydev / "SKILL.md").read_text(encoding="utf-8").splitlines()

    for name in ("SKILL.md", "scripts/agy_run.py", "assets/review.schema.json"):
        assert (easyagy / name).is_file(), name
    assert not (easyagy / "README.md").exists()
    assert not (easyagy / "tests").exists()

    assert (easyresearch / "SKILL.md").is_file()
    assert (easyresearch / "LICENSE").is_file()
    assert not (easyresearch / "references").exists()
    assert not (easyresearch / "README.md").exists()

    for skill in (easydev, easyagy, easyresearch):
        for maintenance in ("README.md", "CHANGELOG.md", "tests"):
            assert not (skill / maintenance).exists(), f"{skill.name}/{maintenance}"
    assert sorted(p.name for p in skills.iterdir()) == ["easyagy", "easydev", "easyresearch"]
    for host_dir in (".pi", ".codex", ".gemini"):
        assert not (tmp_path / host_dir).exists()

    for skill in (easydev, easyagy, easyresearch):
        assert stat.S_IMODE(skill.stat().st_mode) == 0o755, skill.name
    assert stat.S_IMODE((easydev / "SKILL.md").stat().st_mode) == 0o644
    assert stat.S_IMODE((easydev / "scripts" / "ledger.py").stat().st_mode) == 0o755
    assert stat.S_IMODE((easyagy / "SKILL.md").stat().st_mode) == 0o644
    assert stat.S_IMODE((easyagy / "scripts" / "agy_run.py").stat().st_mode) == 0o755
    assert stat.S_IMODE((easyagy / "assets" / "review.schema.json").stat().st_mode) == 0o644

    residue = [
        p for p in tmp_path.rglob("*") if p.name.startswith(".install.") and p.name.endswith(".tmp")
    ]
    assert residue == []

    version_proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "skill_version.py"), str(easydev / "SKILL.md")],
        text=True,
        capture_output=True,
        check=False,
    )
    assert version_proc.returncode == 0, version_proc.stderr
    version = version_proc.stdout.strip()
    assert f"当前版本：`{version}`" in (ROOT / "easydev" / "README.md").read_text(encoding="utf-8")

    assert (tmp_path / ".config" / "agent-rules" / ".backups").is_dir()
    check = run(tmp_path, "--skills", "--check")
    assert check.returncode == 0, check.stdout + check.stderr
    assert "OK: 所有目标与清单一致" in check.stdout


def test_update_install_backs_up_under_config_outside_skills(tmp_path: Path) -> None:
    assert run(tmp_path, "--skills", "--apply").returncode == 0
    skills = tmp_path / ".agents" / "skills"
    easyagy = skills / "easyagy"
    removed = easyagy / "assets" / "review.schema.json"
    removed.unlink()

    proc = run(tmp_path, "--skills", "--apply")
    assert proc.returncode == 0, proc.stderr
    assert removed.is_file()

    backups = sorted(
        p for p in (tmp_path / ".config" / "agent-rules" / ".backups").iterdir() if p.is_dir()
    )
    assert len(backups) == 2
    manifest = json.loads((backups[-1] / "manifest.json").read_text(encoding="utf-8"))
    records = [record for record in manifest["actions"] if record["target"] == str(easyagy)]
    assert len(records) == 1
    record = records[0]
    assert record["prior"] == "dir"
    backup = Path(record["backup"])
    assert backup.parent.parent == backups[-1]
    assert (backup / "SKILL.md").is_file()
    assert not (backup / "assets" / "review.schema.json").exists()
    assert not backup.is_relative_to(tmp_path / ".agents")
    assert sorted(p.name for p in (tmp_path / ".agents").iterdir()) == ["skills"]
    assert sorted(p.name for p in skills.iterdir()) == ["easyagy", "easydev", "easyresearch"]
    assert not list(skills.rglob("manifest.json"))
    assert run(tmp_path, "--skills", "--check").returncode == 0


def test_easydev_readme_remote_install_prompt_contract() -> None:
    readme = (ROOT / "easydev" / "README.md").read_text(encoding="utf-8")
    assert "请安装或更新 Easy" in readme
    assert "https://github.com/chenpey/easy_ai/tree/main/easydev" in readme
    assert "~/.agents/skills/easydev" in readme


def test_source_root_ancestor_named_pycache_does_not_prune_skill_trees(tmp_path: Path) -> None:
    source_root = tmp_path / "__pycache__" / "source"
    source_root.mkdir(parents=True)
    for name in ("AGENTS.md", "agent-rules", "agent-hooks", "easydev", "easyagy", "easyresearch"):
        source = ROOT / name
        target = source_root / name
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
    home = tmp_path / "home"
    home.mkdir()
    proc = run(home, "--skills", "--apply", "--source-root", str(source_root))
    assert proc.returncode == 0, proc.stderr
    installed = home / ".agents" / "skills" / "easydev"
    assert (installed / "references" / "design.md").is_file()
    assert (installed / "scripts" / "ledger.py").is_file()
    assert (home / ".agents" / "skills" / "easyagy" / "assets" / "review.schema.json").is_file()


def test_apply_failure_reports_backup_and_can_rollback(tmp_path: Path) -> None:
    # 构造第二个动作的父目录为普通文件：首个 AGENTS.md 已写入后 apply 失败。
    (tmp_path / ".config").mkdir()
    (tmp_path / ".config" / "agent-hooks").write_text("not a directory\n", encoding="utf-8")
    proc = run(tmp_path, "--rules", "--apply")
    assert proc.returncode != 0
    assert "Traceback" not in proc.stderr, proc.stderr
    assert "Error:" in proc.stderr, proc.stderr
    backups = sorted(
        path
        for path in (tmp_path / ".config" / "agent-rules" / ".backups").iterdir()
        if path.is_dir() and not path.name.startswith(".")
    )
    assert len(backups) == 1
    assert backups[0].name in proc.stderr, proc.stderr
    assert "回滚" in proc.stderr, proc.stderr

    (tmp_path / ".config" / "agent-hooks").unlink()
    rolled = run(tmp_path, "--rollback")
    assert rolled.returncode == 0, rolled.stderr
    assert not (tmp_path / ".config" / "agent-rules" / "AGENTS.md").exists()


@pytest.mark.parametrize(
    "corruption",
    [
        "truncated",
        "missing-actions",
        "missing-backup",
        "null-backup",
        "missing-prior",
        "huge-integer",
    ],
)
def test_rollback_bad_manifest_fails_cleanly_without_traceback(
    tmp_path: Path, corruption: str
) -> None:
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.parent.mkdir(parents=True)
    target.write_text("旧规则\n", encoding="utf-8")
    assert run(tmp_path, "--rules", "--apply").returncode == 0
    current = target.read_text(encoding="utf-8")
    backup = min(
        path
        for path in (tmp_path / ".config" / "agent-rules" / ".backups").iterdir()
        if path.is_dir() and not path.name.startswith(".")
    )
    manifest_path = backup / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if corruption == "truncated":
        manifest_path.write_text("{", encoding="utf-8")
    elif corruption == "missing-actions":
        manifest_path.write_text("{}", encoding="utf-8")
    elif corruption == "missing-backup":
        manifest["actions"][0].pop("backup", None)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    elif corruption == "null-backup":
        manifest["actions"][0]["backup"] = None
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    elif corruption == "missing-prior":
        manifest["actions"][0].pop("prior", None)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    else:
        manifest_path.write_text('{"actions": ' + "1" * 4301 + "}", encoding="utf-8")

    proc = run(tmp_path, "--rollback")
    assert proc.returncode != 0
    assert "Error:" in proc.stderr, proc.stderr
    assert "Traceback" not in proc.stderr, proc.stderr
    assert target.read_text(encoding="utf-8") == current


def test_rollback_latest_ignores_staging_directories(tmp_path: Path) -> None:
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.parent.mkdir(parents=True)
    target.write_text("旧规则\n", encoding="utf-8")
    assert run(tmp_path, "--rules", "--apply").returncode == 0
    current = target.read_text(encoding="utf-8")
    backup_root = tmp_path / ".config" / "agent-rules" / ".backups"
    backup = min(path for path in backup_root.iterdir() if not path.name.startswith("."))
    staging = backup_root / ".staging-99999999999999999999"
    backup.rename(staging)
    manifest = json.loads((staging / "manifest.json").read_text(encoding="utf-8"))
    for record in manifest["actions"]:
        if isinstance(record.get("backup"), str):
            record["backup"] = record["backup"].replace(str(backup), str(staging), 1)
    (staging / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    proc = run(tmp_path, "--rollback")
    assert proc.returncode != 0
    assert "没有备份" in proc.stderr, proc.stderr
    assert target.read_text(encoding="utf-8") == current


@pytest.mark.parametrize("mask", [0o022, 0o000, 0o077])
def test_new_install_directories_ignore_umask(tmp_path: Path, mask: int) -> None:
    previous = os.umask(mask)
    try:
        proc = run(tmp_path, "--all", "--apply")
    finally:
        os.umask(previous)
    assert proc.returncode == 0, proc.stderr
    dirs = [
        tmp_path / ".agents",
        tmp_path / ".agents" / "skills",
        tmp_path / ".agents" / "skills" / "easydev",
        tmp_path / ".agents" / "skills" / "easydev" / "references",
        tmp_path / ".config",
        tmp_path / ".config" / "agent-rules",
        tmp_path / ".config" / "agent-hooks",
        tmp_path / ".dsh",
    ]
    dirs.extend(
        path
        for path in (tmp_path / ".config" / "agent-rules" / ".backups").iterdir()
        if path.is_dir() and not path.name.startswith(".")
    )
    for path in dirs:
        assert stat.S_IMODE(path.stat().st_mode) == 0o755, path
    lock = tmp_path / ".config" / "agent-rules" / ".install.lock"
    assert stat.S_IMODE(lock.stat().st_mode) == 0o600, lock


def test_deeply_nested_install_state_does_not_traceback(tmp_path: Path) -> None:
    assert run(tmp_path, "--skills", "--apply").returncode == 0
    state = tmp_path / ".agents" / "skills" / "easydev" / ".install-state.json"
    state.write_text("[" * 2000 + "]" * 2000, encoding="utf-8")
    proc = run(tmp_path, "--skills", "--check")
    assert proc.returncode != 0
    assert "Traceback" not in proc.stderr, proc.stderr
    assert "DIFF" in proc.stderr or "Error:" in proc.stderr, proc.stderr


def test_apply_waits_for_install_lock(tmp_path: Path) -> None:
    lock_path = tmp_path / ".config" / "agent-rules" / ".install.lock"
    lock_path.parent.mkdir(parents=True)
    env = {**os.environ, "HOME": str(tmp_path), "PYTHONUNBUFFERED": "1"}
    with lock_path.open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        proc = subprocess.Popen(
            [sys.executable, str(INSTALL), "--skills", "--apply"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        try:
            first_line = proc.stdout.readline()
            try:
                proc.wait(timeout=0.5)
                blocked = False
            except subprocess.TimeoutExpired:
                blocked = True
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
        out, err = proc.communicate(timeout=30)
    assert first_line == "组件：skills；动作：写入\n", (first_line, proc.returncode, out, err)
    assert blocked, (proc.returncode, first_line, out, err)
    assert proc.returncode == 0, err


def test_lock_preparation_failure_is_clean(tmp_path: Path) -> None:
    (tmp_path / ".config").mkdir()
    (tmp_path / ".config" / "agent-rules").write_text("not a directory\n", encoding="utf-8")
    proc = run(tmp_path, "--skills", "--apply")
    assert proc.returncode != 0
    assert "Error:" in proc.stderr, proc.stderr
    assert "Traceback" not in proc.stderr, proc.stderr


def test_existing_lock_file_permissions_are_tightened(tmp_path: Path) -> None:
    lock_path = tmp_path / ".config" / "agent-rules" / ".install.lock"
    lock_path.parent.mkdir(parents=True)
    lock_path.write_text("", encoding="utf-8")
    lock_path.chmod(0o644)
    proc = run(tmp_path, "--skills", "--apply")
    assert proc.returncode == 0, proc.stderr
    assert stat.S_IMODE(lock_path.stat().st_mode) == 0o600
