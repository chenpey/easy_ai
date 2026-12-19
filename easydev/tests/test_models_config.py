"""scripts/models.py 的 schema、来源选择与 CLI resolve 回归测试（pytest；被测 models.py 零第三方依赖）。"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "scripts" / "models.py"

_spec = importlib.util.spec_from_file_location("models", MODELS)
models = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(models)

BASE = {
    "developer": {"model": "openai/gpt-6", "reasoning_effort": "high"},
    "reviewer": {"model": "anthropic/claude-5", "reasoning_effort": "medium"},
}
# 用户配置刻意带一个对话指定文件没有的可选角色：若实现做了跨文件合并（补齐缺失键或
# 低优先级覆盖），designer 会出现在结果里，下面的「文件不合并」断言才抓得住。
OTHER = {
    "developer": {"model": "google/gemini-4", "reasoning_effort": "low"},
    "reviewer": {"model": "xai/grok-5", "reasoning_effort": "high"},
    "designer": {"model": "xai/grok-5", "reasoning_effort": "high"},
}


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home_dir = tmp_path / "home"
    home_dir.mkdir()
    monkeypatch.setenv("HOME", str(home_dir))
    return home_dir


@pytest.fixture
def user_config(home: Path) -> Path:
    return home / ".config" / "easydev" / "models.json"


def with_role(role: str, **fields: str) -> dict:
    config = json.loads(json.dumps(BASE))
    config[role].update(fields)
    return config


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def assert_config_rejected(payload: object, needle: str) -> None:
    with pytest.raises(models.ConfigError) as excinfo:
        models.validate_config(payload)
    assert needle in str(excinfo.value), str(excinfo.value)


def assert_overrides_rejected(value: object, needle: str) -> None:
    with pytest.raises(models.ConfigError) as excinfo:
        models.validate_overrides(value)
    assert needle in str(excinfo.value), str(excinfo.value)


def assert_selection(expected_source: str, expected_config: dict, **kwargs: object) -> None:
    selection = models.select(**kwargs)
    assert selection.ok, selection.error
    assert selection.source == expected_source
    assert selection.config == expected_config


def assert_selection_error(needle: str, **kwargs: object) -> None:
    selection = models.select(**kwargs)
    assert not selection.ok
    assert selection.config is None
    assert needle in (selection.error or ""), selection.error


def run_cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(MODELS), *args],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=30,
        cwd=None if cwd is None else str(cwd),
    )


@pytest.mark.parametrize(
    "payload",
    [
        models.builtin_config(),
        with_role("developer", reasoning_effort="off"),
        with_role("reviewer", model="easyagy/gemini-4-neon", reasoning_effort="high"),
        {**BASE, "designer": {"model": "easyagy/gemini-4-neon", "reasoning_effort": "high"}},
        with_role("developer", model="openai/gpt-6-high"),
    ],
    ids=["builtin", "off-effort", "reviewer-easyagy", "designer-easyagy", "name-ending-high"],
)
def test_valid_configs_are_accepted(payload: dict) -> None:
    models.validate_config(payload)


@pytest.mark.parametrize(
    "payload, needle",
    [
        ({**BASE, "upgrades": []}, "未知键"),
        ({**BASE, "extra": 1}, "未知键"),
        ({"developer": BASE["developer"]}, "缺少必需角色"),
        (with_role("developer", model="gpt-6"), "完整 ID"),
        (with_role("developer", model=" openai/gpt-6 "), "首尾空白"),
        (with_role("reviewer", reasoning_effort="turbo"), "不在允许集合内"),
        (with_role("reviewer", reasoning_effort="ultra"), "不在允许集合内"),
        ({**BASE, "designer": {"model": "inherit"}}, "缺少必需字段"),
        (with_role("reviewer", model="easyagy/gemini-4-neon-high"), "模型族"),
        (with_role("reviewer", model="easyagy/-gemini"), "slug"),
        (with_role("reviewer", model="easyagy/ -gemini"), "空白"),
        (with_role("reviewer", model="easyagy/gemini\x00x"), "NUL"),
        (with_role("developer", model="easyagy/gemini-4-neon"), "easyagy"),
        ({**BASE, "windows": {"08:00-20:00": BASE}}, "未知键"),
    ],
    ids=[
        "upgrades-key",
        "unknown-top-level",
        "missing-required-role",
        "model-without-provider",
        "model-whitespace",
        "effort-out-of-range",
        "effort-ultra",
        "designer-missing-field",
        "easyagy-effort-suffix",
        "easyagy-slug-dash",
        "easyagy-slug-whitespace",
        "easyagy-slug-nul",
        "developer-easyagy",
        "windows-key",
    ],
)
def test_invalid_configs_are_rejected(payload: dict, needle: str) -> None:
    assert_config_rejected(payload, needle)


@pytest.mark.parametrize(
    "text, needle",
    [
        ('{"developer": {}, "developer": {}}', "重复键"),
        ('{"developer": }', "JSON 无效"),
    ],
    ids=["duplicate-key", "invalid-json"],
)
def test_invalid_json_text_is_rejected(text: str, needle: str) -> None:
    with pytest.raises(models.ConfigError) as excinfo:
        models.parse_json_text(text)
    assert needle in str(excinfo.value), str(excinfo.value)


def test_role_overrides_accepts_reviewer_easyagy() -> None:
    models.validate_overrides({"reviewer": {"model": "easyagy/gemini-4-neon"}})


@pytest.mark.parametrize(
    "value, needle",
    [
        ({"reviewer": {"model": "easyagy/claude-opus-5-5-xhigh"}}, "模型族"),
        ({"developer": {"model": "easyagy/gemini-4-neon"}}, "easyagy"),
        ({}, "覆盖不能是空对象"),
        (None, "必须是对象"),
    ],
    ids=["easyagy-effort-suffix", "developer-easyagy", "empty-object", "null"],
)
def test_invalid_role_overrides_are_rejected(value: object, needle: str) -> None:
    assert_overrides_rejected(value, needle)


def test_without_config_uses_builtin_defaults() -> None:
    assert_selection("内置默认", models.builtin_config())


def test_user_config_is_selected(user_config: Path) -> None:
    write_json(user_config, OTHER)
    assert_selection("用户配置", OTHER)


def test_explicit_file_wins_without_merging(tmp_path: Path, user_config: Path) -> None:
    write_json(user_config, OTHER)
    write_json(tmp_path / "explicit.json", BASE)
    assert_selection(
        "对话指定文件", BASE, context={"models_file": str(tmp_path / "explicit.json")}
    )
    assert_selection(
        "对话指定文件", BASE, context={"models_file": "explicit.json", "repo_root": str(tmp_path)}
    )
    assert_selection_error("不存在", context={"models_file": str(tmp_path / "missing.json")})


def test_repo_root_never_reads_working_directory_config(
    tmp_path: Path, user_config: Path
) -> None:
    write_json(tmp_path / ".easydev" / "models.json", BASE)
    write_json(user_config, OTHER)
    assert_selection("用户配置", OTHER, context={"repo_root": str(tmp_path)})
    user_config.unlink()
    assert_selection("内置默认", models.builtin_config(), context={"repo_root": str(tmp_path)})


def test_invalid_user_config_stops_instead_of_falling_back(
    user_config: Path
) -> None:
    user_config.parent.mkdir(parents=True, exist_ok=True)
    user_config.write_text('{"developer": }', encoding="utf-8")
    assert_selection_error("用户配置")
    user_config.unlink()
    write_json(user_config, with_role("developer", model="easyagy/gemini-4-neon"))
    assert_selection_error("easyagy")


def test_non_utf8_user_config_stops_instead_of_falling_back(
    user_config: Path,
) -> None:
    user_config.parent.mkdir(parents=True, exist_ok=True)
    user_config.write_bytes(b"\xff\xfe")
    assert_selection_error("不是 UTF-8")


def test_directory_user_config_is_not_a_regular_file(user_config: Path) -> None:
    user_config.mkdir(parents=True)
    assert_selection_error("不是普通文件")


@pytest.mark.parametrize("value", ["", "   ", None, []])
def test_empty_or_non_string_models_file_is_rejected(value: object) -> None:
    assert_selection_error("对话指定的配置文件无效", context={"models_file": value})


def test_deeply_nested_json_is_rejected_without_traceback(
    user_config: Path,
) -> None:
    user_config.parent.mkdir(parents=True, exist_ok=True)
    user_config.write_text("[" * 2000 + "]" * 2000, encoding="utf-8")
    assert_selection_error("JSON 嵌套过深")


def test_huge_integer_json_is_rejected_cleanly(user_config: Path) -> None:
    user_config.parent.mkdir(parents=True, exist_ok=True)
    user_config.write_text('{"huge": ' + "1" * 4301 + "}", encoding="utf-8")
    proc = run_cli("resolve")
    assert proc.returncode != 0
    assert "Traceback" not in proc.stderr, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["ok"] is False
    assert payload["config"] is None
    assert payload["error"]


def test_role_overrides_apply_only_given_fields() -> None:
    overridden = json.loads(json.dumps(models.builtin_config()))
    overridden["reviewer"]["model"] = "openai/gpt-6"
    assert_selection(
        "内置默认",
        overridden,
        context={"role_overrides": {"reviewer": {"model": "openai/gpt-6"}}},
    )
    assert_selection_error("空对象", context={"role_overrides": {}})


def test_symlinked_user_config_is_rejected(
    tmp_path: Path, user_config: Path
) -> None:
    real = tmp_path / "real-user.json"
    write_json(real, OTHER)
    user_config.parent.mkdir(parents=True, exist_ok=True)
    user_config.symlink_to(real)
    assert_selection_error("不能确认配置来源")


def test_symlinked_explicit_file_is_rejected(tmp_path: Path) -> None:
    real = tmp_path / "real-user.json"
    write_json(real, OTHER)
    link = tmp_path / "explicit-link.json"
    link.symlink_to(real)
    assert_selection_error("不能确认配置来源", context={"models_file": str(link)})


def test_injected_env_home_selects_user_config(tmp_path: Path) -> None:
    alt_home = tmp_path / "alt-home"
    write_json(alt_home / ".config" / "easydev" / "models.json", OTHER)
    assert_selection("用户配置", OTHER, env={"HOME": str(alt_home)})


def test_injected_env_without_home_ignores_host_user_config(
    user_config: Path
) -> None:
    write_json(user_config, OTHER)
    assert_selection("内置默认", models.builtin_config(), env={})


def test_size_limit_checks_actual_bytes_when_fstat_lies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    large = tmp_path / "large.json"
    large.write_text(json.dumps(BASE) + " " * models.MAX_CONFIG_BYTES, encoding="utf-8")
    real_fstat = os.fstat

    def lying_fstat(fd: int) -> object:
        """模拟 st_size 失真的卷：大小不可信，只有实际读取长度能定案。"""
        info = real_fstat(fd)
        return type("LyingInfo", (), {"st_mode": info.st_mode, "st_size": 0})()

    monkeypatch.setattr(models.os, "fstat", lying_fstat)
    assert_selection_error("超过大小上限", context={"models_file": str(large)})


def test_config_size_limit_boundary(tmp_path: Path) -> None:
    base_text = json.dumps(BASE)
    pad = models.MAX_CONFIG_BYTES - len(base_text)
    exact = tmp_path / "exact-max.json"
    exact.write_text(base_text + " " * pad, encoding="utf-8")
    assert_selection("对话指定文件", BASE, context={"models_file": str(exact)})
    over = tmp_path / "over-max.json"
    over.write_text(base_text + " " * (pad + 1), encoding="utf-8")
    assert_selection_error("超过大小上限", context={"models_file": str(over)})


def assert_cli(
    expected_ok: bool,
    expected_config: dict | None,
    *args: str,
    cwd: Path | None = None,
    expected_source: str | None = None,
) -> None:
    proc = run_cli(*args, cwd=cwd)
    assert proc.returncode == (0 if expected_ok else 1), proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["ok"] is expected_ok, payload["error"]
    assert payload["config"] == expected_config
    assert (payload["error"] is None) is expected_ok, payload["error"]
    if expected_source is not None:
        assert payload["source"] == expected_source, payload["source"]


def test_cli_resolve_uses_user_config_and_ignores_working_directory_config(
    tmp_path: Path, user_config: Path
) -> None:
    cli_cwd = tmp_path / "cli-cwd"
    write_json(cli_cwd / ".easydev" / "models.json", BASE)
    write_json(user_config, OTHER)
    assert_cli(True, OTHER, "resolve", cwd=cli_cwd, expected_source="用户配置")
    user_config.unlink()
    assert_cli(True, models.builtin_config(), "resolve", cwd=cli_cwd, expected_source="内置默认")
    user_config.write_text('{"developer": }', encoding="utf-8")
    assert_cli(False, None, "resolve", expected_source="用户配置")


@pytest.mark.parametrize(
    "args",
    [("resolve", "--project-root", "cli-cwd"), ("resolve", "--untrusted")],
    ids=["project-root", "untrusted"],
)
def test_cli_rejects_removed_arguments(tmp_path: Path, args: tuple) -> None:
    proc = run_cli(*args, cwd=tmp_path)
    assert proc.returncode == 2
    assert "unrecognized arguments" in proc.stderr
