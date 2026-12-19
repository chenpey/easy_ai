"""CLI end-to-end tests for scripts/install.py (three hosts, skill links, role agents)."""

from __future__ import annotations

import copy
import fcntl
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "scripts" / "install.py"
sys.path.insert(0, str(ROOT / "scripts"))

from models import OPTIONAL_ROLES, REQUIRED_ROLES  # noqa: E402

ROLES = tuple(REQUIRED_ROLES) + tuple(OPTIONAL_ROLES)
ROLE_DOCS = dict(zip(ROLES, ("role-dev.md", "role-review.md", "role-design.md")))
MANAGED_MARKER = "<!-- managed by easy_ai install.py -->"
PROVIDER_MODEL = "magpie/ollama-cloud/deepseek-v4.1-flash:1214"
ANTIGRAVITY_DEV_TOOLS = ("[read_file, edit_file, write_file, run_command, manage_task, search_web]")
ANTIGRAVITY_READ_TOOLS = "[read_file, run_command, search_web]"
RULE_ENTRIES = (
    Path(".dsh") / "AGENTS.md", Path(".gemini") / "config" / "AGENTS.md",
    Path(".config") / "opencode" / "AGENTS.md",
)


def run_installer(executable: Path, home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "HOME": str(home)}
    return subprocess.run(
        [sys.executable, str(executable), *args], text=True, capture_output=True, check=False, env=env, timeout=30,
        stdin=subprocess.DEVNULL,
    )


def run(home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return run_installer(INSTALL, home, *args)


def _assert_clean_error(proc: subprocess.CompletedProcess[str], *needles: str) -> None:
    assert proc.returncode != 0 and "Error:" in proc.stderr and "Traceback" not in proc.stderr, proc.stderr
    for needle in needles:
        assert needle in proc.stderr, (needle, proc.stderr)


def copy_installer(destination: Path, manifest_text: str | None = None) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("install.py", "models.py"):
        shutil.copy2(ROOT / "scripts" / name, destination / name)
    if manifest_text is not None:
        (destination / "sync-manifest.json").write_text(manifest_text, encoding="utf-8")
    return destination / "install.py"


def backup_dirs(home: Path) -> list[Path]:
    root = home / ".config" / "agent-rules" / ".backups"
    if not root.is_dir():
        return []
    return sorted(path for path in root.iterdir() if path.is_dir() and not path.name.startswith("."))


def agent_paths(home: Path, role: str) -> dict[str, Path]:
    return {
        "antigravity": home / ".gemini" / "config" / "agents" / f"easydev-{role}.md",
        "opencode": home / ".config" / "opencode" / "agents" / f"easydev-{role}.md",
    }


def parse_frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), path
    block, separator, _ = text[4:].partition("\n---\n")
    assert separator, path
    fields: dict[str, str] = {}
    for line in block.splitlines():
        key, sep, value = line.partition(": ")
        assert sep and key not in fields, line
        fields[key] = value
    return fields


def write_models(home: Path, config: dict) -> Path:
    path = home / ".config" / "easydev" / "models.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    return path


def expected_antigravity_tools(role: str) -> str:
    return ANTIGRAVITY_DEV_TOOLS if role == ROLES[0] else ANTIGRAVITY_READ_TOOLS


def models_config_a() -> dict:
    return {
        ROLES[0]: {"model": PROVIDER_MODEL, "reasoning_effort": "high"},
        ROLES[1]: {"model": "easyagy/gemini-4-hydrogen", "reasoning_effort": "high"},
        ROLES[2]: {"model": "antigravity/flash", "reasoning_effort": "high"},
    }


def models_config_b() -> dict:
    return {
        ROLES[0]: {"model": "anthropic/claude-opus-4-1", "reasoning_effort": "low"},
        ROLES[1]: {"model": "easyagy/gemini-4-hydrogen", "reasoning_effort": "high"},
        ROLES[2]: {"model": "antigravity/pro", "reasoning_effort": "inherit"},
    }


def test_manifest_declares_three_hosts_and_skill_links() -> None:
    manifest = json.loads((ROOT / "scripts" / "sync-manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == 2
    assert set(manifest) == {"version", "rules", "skills"}
    rules = manifest["rules"]
    assert rules["compose"]["base"] == "agent-rules/base.md"
    assert rules["compose"]["target"] == "~/.config/agent-rules/AGENTS.md"
    assert rules["compose"]["entries"] == {
        "dsh": "~/.dsh/AGENTS.md", "antigravity": "~/.gemini/config/AGENTS.md",
        "opencode": "~/.config/opencode/AGENTS.md",
    }
    assert "entry" not in rules["compose"]
    assert "hosts" not in rules
    for name, spec in manifest["skills"].items():
        assert spec["links"] == [f"~/.gemini/config/skills/{name}"]
    assert manifest["skills"]["easyresearch"]["include"] == ["SKILL.md", "LICENSE"]


def test_all_install_and_check(tmp_path: Path) -> None:
    proc = run(tmp_path, "--all", "--apply")
    assert proc.returncode == 0, proc.stderr

    composed = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    for relative in RULE_ENTRIES:
        entry = tmp_path / relative
        assert entry.is_symlink(), relative
        assert os.readlink(entry) == str(composed)
        assert entry.read_text(encoding="utf-8") == (ROOT / "AGENTS.md").read_text(encoding="utf-8")

    skill = tmp_path / ".agents" / "skills" / "easydev"
    for name in ("SKILL.md", "scripts/ledger.py", "references/standalone.md", "references/role-dev.md"):
        assert (skill / name).is_file(), name
    research_skill = tmp_path / ".agents" / "skills" / "easyresearch"
    assert (research_skill / "SKILL.md").is_file()
    assert (research_skill / "LICENSE").is_file()
    assert not (research_skill / "references").exists()
    assert (tmp_path / ".config" / "agent-hooks" / "codebase_map.py").is_file()

    for name in ("easydev", "easyagy", "easyresearch"):
        link = tmp_path / ".gemini" / "config" / "skills" / name
        assert link.is_symlink(), name
        assert os.readlink(link) == str(tmp_path / ".agents" / "skills" / name)

    for role in ROLES:
        reference = tmp_path / ".agents" / "skills" / "easydev" / "references" / ROLE_DOCS[role]
        for host, path in agent_paths(tmp_path, role).items():
            assert path.is_file() and not path.is_symlink(), (host, role)
            text = path.read_text(encoding="utf-8")
            assert MANAGED_MARKER in text, (host, role)
            assert f"`{reference}`" in text, (host, role)
        opencode = parse_frontmatter(agent_paths(tmp_path, role)["opencode"])
        assert set(opencode) == {"description", "mode"}
        assert opencode["mode"] == "subagent"
        antigravity = parse_frontmatter(agent_paths(tmp_path, role)["antigravity"])
        assert set(antigravity) == {"name", "description", "subagent", "mainAgent", "tools", "model",}
        assert antigravity["name"] == f"easydev-{role}"
        assert antigravity["subagent"] == "true"
        assert antigravity["mainAgent"] == "false"
        assert antigravity["tools"] == expected_antigravity_tools(role)
        assert antigravity["model"] == "inherit"

    check = run(tmp_path, "--all", "--check")
    assert check.returncode == 0, check.stdout + check.stderr


@pytest.mark.parametrize("extra", [("--all", "--hosts", "dsh", "--check"), ("--rules", "--remote-base", ROOT.as_uri(), "--check")])
def test_removed_flags_exit_2(tmp_path: Path, extra: tuple[str, ...]) -> None:
    proc = run(tmp_path, *extra)
    assert proc.returncode == 2 and "unrecognized arguments" in proc.stderr and not (tmp_path / ".dsh").exists()


def test_compose_matches_committed_agents_md() -> None:
    proc = subprocess.run([sys.executable, str(INSTALL), "--compose"], text=True, capture_output=True, check=False, cwd=ROOT, timeout=30, stdin=subprocess.DEVNULL)
    assert proc.returncode == 0 and proc.stdout == (ROOT / "AGENTS.md").read_text(encoding="utf-8"), proc.stderr


def test_rollback_restores_previous_file(tmp_path: Path) -> None:
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.parent.mkdir(parents=True)
    target.write_text("旧规则\n", encoding="utf-8")

    assert run(tmp_path, "--rules", "--apply").returncode == 0
    assert target.read_text(encoding="utf-8") != "旧规则\n"
    for relative in RULE_ENTRIES:
        assert (tmp_path / relative).is_symlink(), relative

    backups = sorted((tmp_path / ".config" / "agent-rules" / ".backups").iterdir())
    assert len(backups) == 1
    assert json.loads((backups[0] / "manifest.json").read_text(encoding="utf-8"))["actions"]

    rolled = run(tmp_path, "--rollback")
    assert rolled.returncode == 0, rolled.stderr
    assert target.read_text(encoding="utf-8") == "旧规则\n"
    for relative in RULE_ENTRIES:
        assert not (tmp_path / relative).exists(), relative


@pytest.mark.parametrize("rel", [".config/agent-rules/AGENTS.md", ".config/agent-hooks/codebase_map.py"])
def test_check_reports_tampered_rules_target(tmp_path: Path, rel: str) -> None:
    assert run(tmp_path, "--rules", "--apply").returncode == 0
    (tmp_path / rel).write_text("tampered\n", encoding="utf-8")
    proc = run(tmp_path, "--rules", "--check")
    assert proc.returncode == 1 and "DIFF" in proc.stderr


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


def test_check_reports_tampered_rule_entries(tmp_path: Path) -> None:
    assert run(tmp_path, "--all", "--apply").returncode == 0
    for relative in RULE_ENTRIES:
        entry = tmp_path / relative
        entry.unlink()
        entry.write_text("被替换的入口\n", encoding="utf-8")

    proc = run(tmp_path, "--all", "--check")
    assert proc.returncode == 1
    assert "DIFF" in proc.stderr
    for relative in RULE_ENTRIES:
        assert str(relative) in proc.stderr


@pytest.mark.parametrize("relative", RULE_ENTRIES)
def test_apply_refuses_real_file_at_symlink_entry(tmp_path: Path, relative: Path) -> None:
    entry = tmp_path / relative
    entry.parent.mkdir(parents=True)
    entry.write_text("旧入口\n", encoding="utf-8")
    _assert_clean_error(run(tmp_path, "--rules", "--apply"), "软链")
    assert entry.read_text(encoding="utf-8") == "旧入口\n" and not (tmp_path / ".config" / "agent-rules" / ".backups").exists()


@pytest.mark.parametrize(("component", "relative"), [
    ("--rules", Path(".dsh") / "AGENTS.md"), ("--rules", Path(".gemini") / "config" / "AGENTS.md"),
    ("--rules", Path(".config") / "opencode" / "AGENTS.md"), ("--skills", Path(".gemini") / "config" / "skills" / "easydev"),
])
def test_apply_refuses_foreign_symlink_before_backup(tmp_path: Path, component: str, relative: Path) -> None:
    target, outside = tmp_path / relative, tmp_path / "outside-target"
    target.parent.mkdir(parents=True)
    outside.write_text("外来源\n", encoding="utf-8")
    target.symlink_to(outside)
    checked = run(tmp_path, component, "--check")
    assert checked.returncode == 1 and "DIFF" in checked.stderr
    _assert_clean_error(run(tmp_path, component, "--apply"), "软链")
    assert target.is_symlink() and os.readlink(target) == str(outside) and outside.read_text(encoding="utf-8") == "外来源\n"
    assert not (tmp_path / ".config" / "agent-rules" / ".backups").exists()
    assert not (tmp_path / (".agents" if component == "--skills" else ".config/agent-rules/AGENTS.md")).exists()


def test_relative_symlinks_to_same_targets_are_accepted(tmp_path: Path) -> None:
    assert run(tmp_path, "--all", "--apply").returncode == 0
    entry = tmp_path / ".dsh" / "AGENTS.md"
    entry.unlink()
    entry.symlink_to("../.config/agent-rules/AGENTS.md")
    skill_link = tmp_path / ".gemini" / "config" / "skills" / "easydev"
    skill_link.unlink()
    skill_link.symlink_to("../../../.agents/skills/easydev")

    checked = run(tmp_path, "--all", "--check")
    assert checked.returncode == 0, checked.stdout + checked.stderr

    applied = run(tmp_path, "--all", "--apply")
    assert applied.returncode == 0, applied.stderr
    assert os.readlink(entry) == "../.config/agent-rules/AGENTS.md"
    assert os.readlink(skill_link) == "../../../.agents/skills/easydev"

    backups_before = backup_dirs(tmp_path)
    assert backups_before
    entry.unlink()
    entry.symlink_to("../elsewhere/AGENTS.md")
    assert run(tmp_path, "--all", "--check").returncode == 1
    refused = run(tmp_path, "--all", "--apply")
    assert refused.returncode != 0
    assert "Error:" in refused.stderr
    assert "软链" in refused.stderr
    assert os.readlink(entry) == "../elsewhere/AGENTS.md"
    backups_after = backup_dirs(tmp_path)
    assert backups_after == backups_before


@pytest.mark.parametrize("host", ["antigravity", "opencode"])
@pytest.mark.parametrize("kind", ["unmanaged", "symlink"])
def test_role_agent_target_conflicts_are_refused(tmp_path: Path, host: str, kind: str) -> None:
    path = agent_paths(tmp_path, ROLES[0])[host]
    path.parent.mkdir(parents=True)
    if kind == "unmanaged":
        path.write_text("用户自建代理\n", encoding="utf-8")
        checked = run(tmp_path, "--skills", "--check")
        assert checked.returncode == 1 and "DIFF" in checked.stderr
        _assert_clean_error(run(tmp_path, "--skills", "--apply"), "标记")
        assert path.read_text(encoding="utf-8") == "用户自建代理\n"
        for role in ROLES:
            for other_host, other in agent_paths(tmp_path, role).items():
                if other != path:
                    assert not other.exists(), (other_host, role)
    else:
        outside = tmp_path / "outside-agent.md"
        outside.write_text("外部内容\n", encoding="utf-8")
        path.symlink_to(outside)
        _assert_clean_error(run(tmp_path, "--skills", "--apply"), "软链")
        assert path.is_symlink() and os.readlink(path) == str(outside) and outside.read_text(encoding="utf-8") == "外部内容\n"
    assert not (tmp_path / ".config" / "agent-rules" / ".backups").exists()


def test_models_config_agent_frontmatter(tmp_path: Path) -> None:
    write_models(tmp_path, models_config_a())
    proc = run(tmp_path, "--all", "--apply")
    assert proc.returncode == 0, proc.stderr

    opencode = parse_frontmatter(agent_paths(tmp_path, ROLES[0])["opencode"])
    assert set(opencode) == {"description", "mode", "model"}
    assert opencode["mode"] == "subagent"
    assert opencode["model"] == json.dumps(f"{PROVIDER_MODEL}#high")
    assert opencode["description"].strip()

    antigravity = parse_frontmatter(agent_paths(tmp_path, ROLES[0])["antigravity"])
    assert set(antigravity) == {"name", "description", "subagent", "mainAgent", "tools", "model",}
    assert antigravity["name"] == f"easydev-{ROLES[0]}"
    assert antigravity["subagent"] == "true"
    assert antigravity["mainAgent"] == "false"
    assert antigravity["tools"] == ANTIGRAVITY_DEV_TOOLS
    assert antigravity["model"] == "inherit"  # 其它完整 ID 不能映射，写 inherit 由路由契约暂停
    for host in ("antigravity", "opencode"):
        assert "reasoning_effort" not in parse_frontmatter(agent_paths(tmp_path, ROLES[0])[host])

    omitted = parse_frontmatter(agent_paths(tmp_path, ROLES[1])["opencode"])
    assert set(omitted) == {"description", "mode"}
    assert omitted["mode"] == "subagent"
    assert "disabled" not in omitted  # easyagy/* 的 effort 由 runner 处理，不 disabled
    # antigravity/* 在 OpenCode 不再省略 model（非 inherit/easyagy* 均按配置写出）
    designer_opencode = parse_frontmatter(agent_paths(tmp_path, ROLES[2])["opencode"])
    assert set(designer_opencode) == {"description", "mode", "model"}
    assert designer_opencode["model"] == json.dumps("antigravity/flash#high")

    reviewer = parse_frontmatter(agent_paths(tmp_path, ROLES[1])["antigravity"])
    assert set(reviewer) == {"name", "description", "subagent", "mainAgent", "tools", "model",}
    assert reviewer["tools"] == ANTIGRAVITY_READ_TOOLS
    assert reviewer["model"] == "inherit"  # easyagy/ 走 runner，不写宿主模型
    designer = parse_frontmatter(agent_paths(tmp_path, ROLES[2])["antigravity"])
    assert set(designer) == {"name", "description", "subagent", "mainAgent", "tools", "model",}
    assert designer["tools"] == ANTIGRAVITY_READ_TOOLS
    assert designer["model"] == "flash"
    assert "reasoning_effort" not in designer

    for role in ROLES:
        reference = tmp_path / ".agents" / "skills" / "easydev" / "references" / ROLE_DOCS[role]
        for path in agent_paths(tmp_path, role).values():
            text = path.read_text(encoding="utf-8")
            assert MANAGED_MARKER in text
            assert f"`{reference}`" in text
            assert str(tmp_path) in text


def test_models_config_missing_designer_defaults_to_inherit(tmp_path: Path) -> None:
    write_models(
        tmp_path,
        {
            ROLES[0]: {"model": "inherit", "reasoning_effort": "high"},
            ROLES[1]: {"model": PROVIDER_MODEL, "reasoning_effort": "inherit"},
        },
    )
    proc = run(tmp_path, "--skills", "--apply")
    assert proc.returncode == 0, proc.stderr

    assert parse_frontmatter(agent_paths(tmp_path, ROLES[2])["antigravity"])["model"] == "inherit"
    assert set(parse_frontmatter(agent_paths(tmp_path, ROLES[2])["opencode"])) == {"description", "mode",}
    # model=inherit 时即使 effort 非 inherit 也省略 model
    disabled = parse_frontmatter(agent_paths(tmp_path, ROLES[0])["opencode"])
    assert set(disabled) == {"description", "mode", "disabled",}
    assert disabled["disabled"] == "true"  # 无法在 OpenCode 表示，停用并要求路由停派
    # effort=inherit 时不追加 #inherit 后缀
    developer_opencode = parse_frontmatter(agent_paths(tmp_path, ROLES[1])["opencode"])
    assert set(developer_opencode) == {"description", "mode", "model"}
    assert developer_opencode["model"] == json.dumps(PROVIDER_MODEL)
    assert run(tmp_path, "--skills", "--check").returncode == 0


def test_config_change_check_apply_and_rollback(tmp_path: Path) -> None:
    write_models(tmp_path, models_config_a())
    assert run(tmp_path, "--skills", "--apply").returncode == 0
    developer = agent_paths(tmp_path, ROLES[0])
    designer = agent_paths(tmp_path, ROLES[2])
    before_developer = {host: path.read_text(encoding="utf-8") for host, path in developer.items()}
    before_designer = {host: path.read_text(encoding="utf-8") for host, path in designer.items()}
    reviewer_before = agent_paths(tmp_path, ROLES[1])["opencode"].read_text(encoding="utf-8")

    write_models(tmp_path, models_config_b())
    checked = run(tmp_path, "--skills", "--check")
    assert checked.returncode == 1
    assert "DIFF" in checked.stderr
    assert "easydev-" in checked.stderr

    applied = run(tmp_path, "--skills", "--apply")
    assert applied.returncode == 0, applied.stderr
    assert parse_frontmatter(developer["opencode"])["model"] == json.dumps("anthropic/claude-opus-4-1#low")
    assert parse_frontmatter(developer["antigravity"])["model"] == "inherit"
    assert parse_frontmatter(designer["antigravity"])["model"] == "pro"
    designer_opencode = parse_frontmatter(designer["opencode"])
    assert set(designer_opencode) == {"description", "mode", "model"}
    assert designer_opencode["model"] == json.dumps("antigravity/pro")
    assert agent_paths(tmp_path, ROLES[1])["opencode"].read_text(encoding="utf-8") == reviewer_before
    assert run(tmp_path, "--skills", "--check").returncode == 0

    rolled = run(tmp_path, "--rollback")
    assert rolled.returncode == 0, rolled.stderr
    for host, path in developer.items():
        assert path.read_text(encoding="utf-8") == before_developer[host]
    for host, path in designer.items():
        assert path.read_text(encoding="utf-8") == before_designer[host]
    assert run(tmp_path, "--skills", "--check").returncode == 1


def test_rollback_removes_new_skill_links_and_role_agents(tmp_path: Path) -> None:
    assert run(tmp_path, "--skills", "--apply").returncode == 0
    link = tmp_path / ".gemini" / "config" / "skills" / "easydev"
    assert link.is_symlink()
    for role in ROLES:
        for path in agent_paths(tmp_path, role).values():
            assert path.is_file()

    rolled = run(tmp_path, "--rollback")
    assert rolled.returncode == 0, rolled.stderr
    assert not link.exists() and not link.is_symlink()
    for role in ROLES:
        for path in agent_paths(tmp_path, role).values():
            assert not path.exists(), (role, path)


@pytest.mark.parametrize("kind", ["invalid-json", "symlink", "oversize", "non-utf8", "directory"])
def test_invalid_models_config_fails_before_backup(tmp_path: Path, kind: str) -> None:
    config = tmp_path / ".config" / "easydev" / "models.json"
    config.parent.mkdir(parents=True)
    if kind == "invalid-json":
        config.write_text("{", encoding="utf-8")
    elif kind == "symlink":
        valid = tmp_path / "valid-models.json"
        valid.write_text(json.dumps(models_config_a()), encoding="utf-8")
        config.symlink_to(valid)
    elif kind == "oversize":
        config.write_text(" " * (512 * 1024 + 1), encoding="utf-8")
    elif kind == "non-utf8":
        config.write_bytes(b"\xff\xfe")
    else:
        config.mkdir()

    proc = run(tmp_path, "--all", "--apply")
    assert proc.returncode != 0
    assert "Error:" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert "模型配置" in proc.stderr
    assert not (tmp_path / ".config" / "agent-rules").exists()
    assert not (tmp_path / ".config" / "opencode").exists()
    assert not (tmp_path / ".agents").exists()
    assert not (tmp_path / ".dsh").exists()
    assert not (tmp_path / ".gemini").exists()


def test_rollback_rejects_unknown_backup_name(tmp_path: Path) -> None:
    assert run(tmp_path, "--rules", "--apply").returncode == 0
    proc = run(tmp_path, "--rollback", "../../etc")
    assert proc.returncode != 0
    assert "不存在" in proc.stderr
    assert (tmp_path / ".dsh" / "AGENTS.md").exists()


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


def test_merge_and_check_unmanaged_same_name_and_missing_state_files(tmp_path: Path) -> None:
    assert run(tmp_path, "--skills", "--apply").returncode == 0
    skill = tmp_path / ".agents" / "skills" / "easydev"
    state_path = skill / ".install-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state.pop("references/design.md")
    state_path.write_text(json.dumps(state), encoding="utf-8")
    conflict = skill / "references" / "design.md"
    conflict.write_text("自建同名\n", encoding="utf-8")
    (skill / "references" / "triage.md").unlink()
    checked = run(tmp_path, "--skills", "--check")
    assert checked.returncode == 1 and "DIFF" in checked.stderr and conflict.read_text(encoding="utf-8") == "自建同名\n"
    applied = run(tmp_path, "--skills", "--apply")
    assert applied.returncode == 0 and "CONFLICT" in applied.stderr and conflict.read_text(encoding="utf-8") == "自建同名\n" and (skill / "references" / "triage.md").is_file()
    assert run(tmp_path, "--skills", "--check").returncode == 1
    conflict.unlink()
    missing = run(tmp_path, "--skills", "--check")
    assert missing.returncode == 1 and "DIFF" in missing.stderr
    assert run(tmp_path, "--skills", "--apply").returncode == 0
    notes = skill / "notes.md"
    notes.write_text("自建\n", encoding="utf-8")
    clean = run(tmp_path, "--skills", "--check")
    assert clean.returncode == 0 and notes.read_text(encoding="utf-8") == "自建\n", clean.stdout + clean.stderr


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
    for skill in (easydev, easyagy, easyresearch):
        link = tmp_path / ".gemini" / "config" / "skills" / skill.name
        assert link.is_symlink(), skill.name
        assert os.readlink(link) == str(skill)

    for skill in (easydev, easyagy, easyresearch):
        assert stat.S_IMODE(skill.stat().st_mode) == 0o755, skill.name
    assert stat.S_IMODE((easydev / "SKILL.md").stat().st_mode) == 0o644
    assert stat.S_IMODE((easydev / "scripts" / "ledger.py").stat().st_mode) == 0o755
    assert stat.S_IMODE((easyagy / "SKILL.md").stat().st_mode) == 0o644
    assert stat.S_IMODE((easyagy / "scripts" / "agy_run.py").stat().st_mode) == 0o755
    assert stat.S_IMODE((easyagy / "assets" / "review.schema.json").stat().st_mode) == 0o644

    residue = [p for p in tmp_path.rglob("*") if p.name.startswith(".install.") and p.name.endswith(".tmp")]
    assert residue == []

    version_proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "skill_version.py"), str(easydev / "SKILL.md")], text=True,
        capture_output=True, check=False, timeout=30, stdin=subprocess.DEVNULL,
    )
    assert version_proc.returncode == 0, version_proc.stderr
    version = version_proc.stdout.strip()
    root_readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"| [EasyDev](easydev/README.md) | {version} |" in root_readme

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

    backups = sorted(p for p in (tmp_path / ".config" / "agent-rules" / ".backups").iterdir() if p.is_dir())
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
    backups = backup_dirs(tmp_path)
    assert len(backups) == 1
    assert backups[0].name in proc.stderr, proc.stderr
    assert "回滚" in proc.stderr, proc.stderr

    (tmp_path / ".config" / "agent-hooks").unlink()
    rolled = run(tmp_path, "--rollback")
    assert rolled.returncode == 0, rolled.stderr
    assert not (tmp_path / ".config" / "agent-rules" / "AGENTS.md").exists()


@pytest.mark.parametrize("corruption", [
    "truncated", "missing-actions", "missing-backup", "null-backup", "missing-prior", "huge-integer", "duplicate-key",
])
def test_rollback_bad_manifest_fails_cleanly_without_traceback(tmp_path: Path, corruption: str) -> None:
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.parent.mkdir(parents=True)
    target.write_text("旧规则\n", encoding="utf-8")
    assert run(tmp_path, "--rules", "--apply").returncode == 0
    current = target.read_text(encoding="utf-8")
    manifest_path = backup_dirs(tmp_path)[-1] / "manifest.json"
    text = manifest_path.read_text(encoding="utf-8")
    manifest = json.loads(text)
    if corruption == "truncated": manifest_path.write_text("{", encoding="utf-8")
    elif corruption == "missing-actions": manifest_path.write_text("{}", encoding="utf-8")
    elif corruption == "huge-integer": manifest_path.write_text('{"actions": ' + "1" * 4301 + "}", encoding="utf-8")
    elif corruption == "duplicate-key": manifest_path.write_text(text.replace("{", '{\n  "created_at": "duplicate",', 1), encoding="utf-8")
    else:
        if corruption == "missing-backup": manifest["actions"][0].pop("backup", None)
        elif corruption == "null-backup": manifest["actions"][0]["backup"] = None
        else: manifest["actions"][0].pop("prior", None)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    _assert_clean_error(run(tmp_path, "--rollback"))
    assert target.read_text(encoding="utf-8") == current


def test_rollback_latest_ignores_staging_directories(tmp_path: Path) -> None:
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.parent.mkdir(parents=True)
    target.write_text("旧规则\n", encoding="utf-8")
    assert run(tmp_path, "--rules", "--apply").returncode == 0
    current = target.read_text(encoding="utf-8")
    backup_root = tmp_path / ".config" / "agent-rules" / ".backups"
    backups = backup_dirs(tmp_path)
    assert backups
    backup = backups[0]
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
        tmp_path / ".agents", tmp_path / ".agents" / "skills", tmp_path / ".agents" / "skills" / "easydev",
        tmp_path / ".agents" / "skills" / "easydev" / "references", tmp_path / ".config",
        tmp_path / ".config" / "agent-rules", tmp_path / ".config" / "agent-hooks",
        tmp_path / ".config" / "opencode", tmp_path / ".config" / "opencode" / "agents", tmp_path / ".dsh",
        tmp_path / ".gemini", tmp_path / ".gemini" / "config", tmp_path / ".gemini" / "config" / "skills",
        tmp_path / ".gemini" / "config" / "agents",
    ]
    backups = backup_dirs(tmp_path)
    assert backups
    dirs.extend(backups)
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
            [sys.executable, str(INSTALL), "--skills", "--apply"], text=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=env,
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


def valid_manifest() -> dict:
    return json.loads((ROOT / "scripts" / "sync-manifest.json").read_text(encoding="utf-8"))


def test_validate_manifest_accepts_repository_manifest() -> None:
    import install

    manifest = valid_manifest()
    assert install.validate_manifest(manifest) is manifest


_DELETE = object()


@pytest.mark.parametrize("name,path,value", [
    ("missing-easydev", ("skills", "easydev"), _DELETE), ("version-bool", ("version",), True),
    ("top-level-extra", ("extra",), {}), ("rules-extra", ("rules", "hosts"), []),
    ("compose-missing-entries", ("rules", "compose", "entries"), _DELETE),
    ("compose-base-empty", ("rules", "compose", "base"), ""),
    ("entries-empty", ("rules", "compose", "entries"), {}),
    ("entries-value-empty", ("rules", "compose", "entries", "dsh"), ""),
    ("shared-not-list", ("rules", "shared"), {}), ("shared-extra-key", ("rules", "shared", 0, "extra"), "x"),
    ("shared-source-empty", ("rules", "shared", 0, "source"), ""), ("skills-empty", ("skills",), {}),
    ("skill-extra-key", ("skills", "easydev", "extra"), "x"), ("skill-source-empty", ("skills", "easydev", "source"), ""),
    ("skill-include-empty", ("skills", "easydev", "include"), []),
    ("skill-include-non-string", ("skills", "easydev", "include"), [1]),
    ("skill-links-non-string", ("skills", "easydev", "links"), [1]),
    ("skill-target-empty", ("skills", "easydev", "target"), ""),
])
def test_validate_manifest_rejects_invalid_shapes(name: str, path: tuple, value: object) -> None:
    import install
    data = copy.deepcopy(valid_manifest())
    cur = data
    for key in path[:-1]:
        cur = cur[key]
    if value is _DELETE:
        del cur[path[-1]]
    else:
        cur[path[-1]] = value
    with pytest.raises(ValueError) as excinfo:
        install.validate_manifest(data)
    assert str(excinfo.value), name


@pytest.mark.parametrize("corruption", ["duplicate-key", "missing-easydev"])
def test_invalid_manifest_fails_cleanly_without_traceback(tmp_path: Path, corruption: str) -> None:
    text = (ROOT / "scripts" / "sync-manifest.json").read_text(encoding="utf-8")
    if corruption == "duplicate-key":
        broken = text.replace('"version": 2,', '"version": 2,\n  "version": 2,', 1)
        needle = "重复键"
    else:
        data = json.loads(text)
        del data["skills"]["easydev"]
        broken = json.dumps(data, ensure_ascii=False)
        needle = "easydev"
    assert broken != text
    installer = copy_installer(tmp_path / "installer", broken)
    proc = run_installer(installer, tmp_path / "home", "--rules", "--check")
    assert proc.returncode != 0
    assert "Error:" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert needle in proc.stderr



SKILL_STATE_KINDS = (
    "duplicate-key", "truncated", "invalid-sha256", "escaping-path", "non-object", "deep-nesting", "state-symlink",
    "state-directory",
)


def damage_skill_state(skill: Path, outside: Path, kind: str) -> None:
    state_path = skill / ".install-state.json"
    text = state_path.read_text(encoding="utf-8")
    if kind == "duplicate-key":
        state_path.write_text(text.replace("{", '{\n  "SKILL.md": "' + "0" * 64 + '",', 1), encoding="utf-8",)
    elif kind == "truncated":
        state_path.write_text("{", encoding="utf-8")
    elif kind == "invalid-sha256":
        state = json.loads(text)
        state["SKILL.md"] = "Z" * 64
        state_path.write_text(json.dumps(state), encoding="utf-8")
    elif kind == "escaping-path":
        state = json.loads(text)
        state["../outside-known.txt"] = hashlib.sha256(outside.read_bytes()).hexdigest()
        state_path.write_text(json.dumps(state), encoding="utf-8")
    elif kind == "non-object":
        state_path.write_text("[]", encoding="utf-8")
    elif kind == "deep-nesting":
        state_path.write_text("[" * 2000 + "]" * 2000, encoding="utf-8")
    elif kind == "state-symlink":
        outside_state = outside.parent / "outside-state.json"
        outside_state.write_text(text, encoding="utf-8")
        state_path.unlink()
        state_path.symlink_to(outside_state)
    elif kind == "state-directory":
        state_path.unlink()
        state_path.mkdir()
    else:
        raise AssertionError(kind)


@pytest.mark.parametrize("kind", SKILL_STATE_KINDS)
def test_damaged_skill_state_fails_closed_before_backup(tmp_path: Path, kind: str) -> None:
    assert run(tmp_path, "--skills", "--apply").returncode == 0
    skill = tmp_path / ".agents" / "skills" / "easydev"
    local = skill / "SKILL.md"
    local.write_text("本地改动\n", encoding="utf-8")
    outside = tmp_path / "outside-known.txt"
    outside.write_text("根外内容\n", encoding="utf-8")
    backups_before = backup_dirs(tmp_path)
    local_before = local.read_bytes()
    outside_before = outside.read_bytes()

    damage_skill_state(skill, outside, kind)

    checked = run(tmp_path, "--skills", "--check")
    assert checked.returncode == 1
    assert "DIFF" in checked.stderr
    assert "Traceback" not in checked.stderr
    assert local.read_bytes() == local_before
    assert outside.read_bytes() == outside_before

    proc = run(tmp_path, "--skills", "--apply")
    assert proc.returncode != 0
    assert "Error:" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert "MIGRATE" not in proc.stderr
    assert backup_dirs(tmp_path) == backups_before
    assert local.read_bytes() == local_before
    assert outside.read_bytes() == outside_before


def test_stateless_nonempty_skill_directory_migrates_on_first_apply(tmp_path: Path) -> None:
    skill = tmp_path / ".agents" / "skills" / "easydev"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("旧版\n", encoding="utf-8")
    note = skill / "notes.md"
    note.write_text("自建\n", encoding="utf-8")
    assert not (skill / ".install-state.json").exists()

    proc = run(tmp_path, "--skills", "--apply")
    assert proc.returncode == 0, proc.stderr
    assert "MIGRATE" in proc.stderr
    assert (skill / "SKILL.md").read_bytes() == (ROOT / "easydev" / "SKILL.md").read_bytes()
    assert note.read_text(encoding="utf-8") == "自建\n"
    state = json.loads((skill / ".install-state.json").read_text(encoding="utf-8"))
    assert state["SKILL.md"] == hashlib.sha256((skill / "SKILL.md").read_bytes()).hexdigest()
    backups = backup_dirs(tmp_path)
    assert len(backups) == 1
    manifest = json.loads((backups[0] / "manifest.json").read_text(encoding="utf-8"))
    record = next(item for item in manifest["actions"] if item["target"] == str(skill))
    assert record["prior"] == "dir"
    assert (Path(record["backup"]) / "SKILL.md").read_text(encoding="utf-8") == "旧版\n"
    assert run(tmp_path, "--skills", "--check").returncode == 0


@pytest.mark.parametrize("kind", ["skill-dir", "ancestor", "intermediate"])
def test_apply_refuses_symlinked_skill_paths(tmp_path: Path, kind: str) -> None:
    if kind == "skill-dir":
        outside = tmp_path / "outside-skill"
        outside.mkdir()
        link = tmp_path / ".agents" / "skills" / "easydev"
        link.parent.mkdir(parents=True)
        link.symlink_to(outside)
        _assert_clean_error(run(tmp_path, "--skills", "--apply"), "软链")
        assert link.is_symlink()
        return
    if kind == "ancestor":
        outside = tmp_path / "outside-skills"
        outside.mkdir()
        (outside / "sentinel.txt").write_text("根外\n", encoding="utf-8")
        (tmp_path / ".agents").mkdir()
        link = tmp_path / ".agents" / "skills"
        link.symlink_to(outside)
        backups_before = []
    else:
        assert run(tmp_path, "--skills", "--apply").returncode == 0
        skill = tmp_path / ".agents" / "skills" / "easydev"
        outside = tmp_path / "outside-references"
        shutil.move(str(skill / "references"), str(outside))
        link = skill / "references"
        link.symlink_to(outside)
        (outside / "design.md").write_text("根外原内容\n", encoding="utf-8")
        backups_before = backup_dirs(tmp_path)
    before = {p.relative_to(outside).as_posix(): p.read_bytes() for p in outside.rglob("*") if p.is_file()}
    checked = run(tmp_path, "--skills", "--check")
    assert checked.returncode == 1 and "DIFF" in checked.stderr and "Traceback" not in checked.stderr
    proc = run(tmp_path, "--skills", "--apply")
    _assert_clean_error(proc)
    if kind == "ancestor":
        assert "软链" in proc.stderr or "符号链接" in proc.stderr
    else:
        assert "MIGRATE" not in proc.stderr
    assert link.is_symlink() and backup_dirs(tmp_path) == backups_before
    assert {p.relative_to(outside).as_posix(): p.read_bytes() for p in outside.rglob("*") if p.is_file()} == before


def test_apply_creates_missing_skill_target(tmp_path: Path) -> None:
    assert not (tmp_path / ".agents").exists()
    proc = run(tmp_path, "--skills", "--apply")
    assert proc.returncode == 0, proc.stderr
    assert (tmp_path / ".agents" / "skills" / "easydev" / "SKILL.md").is_file()
    assert run(tmp_path, "--skills", "--check").returncode == 0


def test_rollback_works_without_manifest_or_profile(tmp_path: Path) -> None:
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.parent.mkdir(parents=True)
    target.write_text("旧规则\n", encoding="utf-8")
    assert run(tmp_path, "--rules", "--apply").returncode == 0
    assert target.read_text(encoding="utf-8") != "旧规则\n"

    installer = copy_installer(tmp_path / "standalone-installer")
    assert not (installer.parent / "sync-manifest.json").exists()
    proc = run_installer(installer, tmp_path, "--rollback")
    assert proc.returncode == 0, proc.stderr
    assert target.read_text(encoding="utf-8") == "旧规则\n"
    for relative in RULE_ENTRIES:
        assert not (tmp_path / relative).exists(), relative


@pytest.mark.parametrize(
    "flags",
    [
        ("--compose", "--rules"), ("--compose", "--skills"), ("--compose", "--all"), ("--compose", "--check"),
        ("--compose", "--apply"), ("--compose", "--rollback"), ("--rollback", "--rules"),
        ("--rollback", "--skills"), ("--rollback", "--all"), ("--rollback", "--profile", "default"),
    ],
)
def test_invalid_flag_combinations_exit_2(tmp_path: Path, flags: tuple[str, ...]) -> None:
    proc = run(tmp_path, *flags)
    assert proc.returncode == 2, proc.stderr
    assert "error:" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert not (tmp_path / ".config").exists()
    assert not (tmp_path / ".agents").exists()


def test_load_models_config_missing_defaults_all_roles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import install

    monkeypatch.setenv("HOME", str(tmp_path))
    assert not (tmp_path / ".config" / "easydev").exists()
    assert install.load_models_config() == {
        role: {"model": "inherit", "reasoning_effort": "inherit"} for role in ROLES
    }


def test_load_models_config_rejects_symlink(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import install

    monkeypatch.setenv("HOME", str(tmp_path))
    real = tmp_path / "valid-models.json"
    real.write_text(json.dumps(models_config_a()), encoding="utf-8")
    config = tmp_path / ".config" / "easydev" / "models.json"
    config.parent.mkdir(parents=True)
    config.symlink_to(real)
    with pytest.raises(SystemExit) as excinfo:
        install.load_models_config()
    assert "软链" in str(excinfo.value)


@pytest.mark.parametrize(("extra_bytes", "accepted"), [(0, True), (1, False)])
def test_load_models_config_size_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extra_bytes: int, accepted: bool,
) -> None:
    import install

    monkeypatch.setenv("HOME", str(tmp_path))
    limit = 512 * 1024
    payload = json.dumps(models_config_a(), ensure_ascii=False).encode("utf-8")
    assert len(payload) < limit
    data = payload + b" " * (limit - len(payload) + extra_bytes)
    config = tmp_path / ".config" / "easydev" / "models.json"
    config.parent.mkdir(parents=True)
    config.write_bytes(data)
    assert len(data) == limit + extra_bytes
    if accepted:
        loaded = install.load_models_config()
        assert loaded[ROLES[0]]["model"] == models_config_a()[ROLES[0]]["model"]
    else:
        with pytest.raises(SystemExit) as excinfo:
            install.load_models_config()
        assert "大小上限" in str(excinfo.value)


@pytest.mark.parametrize(
    ("model", "effort", "expected"),
    [
        ("vendor/model#tag", "high", "vendor/model#tag#high"),
        ("vendor/model: beta #note", "inherit", "vendor/model: beta #note"),
    ],
)
def test_render_agent_opencode_model_is_yaml_safe(model: str, effort: str, expected: str) -> None:
    import yaml

    import install

    text = install.render_agent(
        "opencode", ROLES[0], {"model": model, "reasoning_effort": effort}, "/tmp/ref.md"
    ).decode("utf-8")
    assert f"model: {json.dumps(expected, ensure_ascii=False)}" in text
    frontmatter = text.split("\n---\n", 1)[0]
    assert yaml.safe_load(frontmatter)["model"] == expected


def test_apply_failure_restores_original_state_immediately(tmp_path: Path) -> None:
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.parent.mkdir(parents=True)
    target.write_text("旧规则\n", encoding="utf-8")
    (tmp_path / ".config" / "agent-hooks").write_text("not a directory\n", encoding="utf-8")

    proc = run(tmp_path, "--rules", "--apply")
    assert proc.returncode != 0
    assert "Traceback" not in proc.stderr
    assert "Error:" in proc.stderr
    assert "已自动回滚原状态" in proc.stderr
    assert "自动回滚失败" not in proc.stderr
    assert target.read_text(encoding="utf-8") == "旧规则\n"
    backups = backup_dirs(tmp_path)
    assert len(backups) == 1
    assert backups[0].name in proc.stderr
    manifest = json.loads((backups[0] / "manifest.json").read_text(encoding="utf-8"))
    first = manifest["actions"][0]
    assert first["prior"] == "file"
    assert Path(first["backup"]).read_text(encoding="utf-8") == "旧规则\n"


def _setup_midway_apply_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail_exc: BaseException, *,
    restore_exc: BaseException | None = None, fail_on_call: int = 2,
) -> tuple[Any, list[dict], Path, list[str]]:
    """准备含旧规则的 rules 安装环境，在第 fail_on_call 次 apply_action 抛出 fail_exc；
    当 restore_exc 非空时注入 _restore_records 失败桩。返回 (install, actions, target, calls)。
    """
    import install

    monkeypatch.setenv("HOME", str(tmp_path))
    target = tmp_path / ".config" / "agent-rules" / "AGENTS.md"
    target.parent.mkdir(parents=True)
    target.write_text("旧规则\n", encoding="utf-8")
    actions = install.build_actions(install.load_manifest(str(ROOT / "scripts")), "rules", str(ROOT), "default")
    real_apply = install.apply_action
    calls: list[str] = []

    def _failing_apply(action: dict) -> None:
        calls.append(action["target"])
        if len(calls) == fail_on_call:
            raise fail_exc
        real_apply(action)

    monkeypatch.setattr(install, "apply_action", _failing_apply)
    if restore_exc is not None:
        # 严格对齐 scripts/install.py::_restore_records(records, rollback_pre=None)
        def _failing_restore(records: list[dict], rollback_pre: str | None = None) -> None:
            raise restore_exc

        monkeypatch.setattr(install, "_restore_records", _failing_restore)
    return install, actions, target, calls


@pytest.mark.parametrize("fail_exc,restore_exc,exc_type,must_in,must_not,restored", [
    (SystemExit(3), None, SystemExit, ("Error:", "已自动回滚原状态"), ("Traceback",), True),
    (KeyboardInterrupt(), None, KeyboardInterrupt, ("已中断", "已自动回滚原状态"), ("Traceback",), True),
    (RuntimeError("模拟写入失败"), RuntimeError("模拟回滚失败"), SystemExit, ("模拟写入失败", "自动回滚失败", "模拟回滚失败", "原备份保留于", "请手动执行 scripts/install.py --rollback"), ("已自动回滚",), False),
])
def test_apply_midway_failure_and_rollback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], fail_exc: BaseException, restore_exc: BaseException | None, exc_type: type[BaseException], must_in: tuple[str, ...], must_not: tuple[str, ...], restored: bool) -> None:
    install, actions, target, calls = _setup_midway_apply_failure(tmp_path, monkeypatch, fail_exc, restore_exc=restore_exc)
    with pytest.raises(exc_type) as excinfo:
        install.run_apply(actions)
    text = capsys.readouterr().err if exc_type is KeyboardInterrupt else str(excinfo.value)
    assert all(s in text for s in must_in) and all(s not in text for s in must_not), text
    assert len(calls) == 2 and len(backup_dirs(tmp_path)) == 1
    assert (target.read_text(encoding="utf-8") == "旧规则\n") is restored


def test_compose_invalid_utf8_source_fails_cleanly(tmp_path: Path) -> None:
    source = tmp_path / "source"
    (source / "agent-rules" / "profiles").mkdir(parents=True)
    (source / "agent-rules" / "base.md").write_bytes(b"\xff\xfe")
    (source / "agent-rules" / "profiles" / "default.md").write_text("profile\n", encoding="utf-8")
    proc = run(tmp_path / "home", "--compose", "--source-root", str(source))
    assert proc.returncode != 0
    assert "Error:" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert "UTF-8" in proc.stderr
