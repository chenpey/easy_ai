"""scripts/models.py 的 schema、validator 与 JSON 解析回归测试（pytest；被测模块零第三方依赖）。"""

from __future__ import annotations

import copy
import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "scripts" / "models.py"

_spec = importlib.util.spec_from_file_location("models", MODELS)
models = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(models)

DEVELOPER = models.REQUIRED_ROLES[0]
REVIEWER = models.REQUIRED_ROLES[1]
DESIGNER = models.OPTIONAL_ROLES[0]

BASE = {
    DEVELOPER: {"model": "openai/gpt-6", "reasoning_effort": "high"},
    REVIEWER: {"model": "anthropic/claude-5", "reasoning_effort": "medium"},
}


def with_role(role: str, **fields: str) -> dict:
    config = copy.deepcopy(BASE)
    config[role].update(fields)
    return config


def all_inherit() -> dict:
    role = {"model": "inherit", "reasoning_effort": "inherit"}
    return {name: dict(role) for name in models.REQUIRED_ROLES + models.OPTIONAL_ROLES}


def assert_config_rejected(payload: object, needle: str) -> None:
    with pytest.raises(models.ConfigError) as excinfo:
        models.validate_config(payload)
    assert needle in str(excinfo.value), str(excinfo.value)


@pytest.mark.parametrize(
    "payload",
    [
        BASE, all_inherit(), with_role(DEVELOPER, reasoning_effort="off"),
        with_role(REVIEWER, model="easyagy/gemini-4-neon", reasoning_effort="high"),
        {**BASE, DESIGNER: {"model": "easyagy/gemini-4-neon", "reasoning_effort": "high"}},
        with_role(DEVELOPER, model="openai/gpt-6-high"),
        with_role(REVIEWER, model="google/gemini-4", reasoning_effort="low"),
    ],
    ids=[
        "base", "all-inherit", "off-effort", "reviewer-easyagy", "designer-easyagy", "name-ending-high",
        "other-provider",
    ],
)
def test_valid_configs_are_accepted(payload: dict) -> None:
    models.validate_config(payload)


@pytest.mark.parametrize("effort", ["inherit", "off", "minimal", "low", "medium", "high", "xhigh", "max"],)
def test_validate_effort_accepts_allowed_values(effort: str) -> None:
    models.validate_effort(effort, "$.reasoning_effort")


@pytest.mark.parametrize(
    "effort", ["turbo", "ultra", "", "HIGH", " high", None, 1],
    ids=["turbo", "ultra", "empty", "uppercase", "leading-space", "null", "non-string"],
)
def test_validate_effort_rejects_disallowed_values(effort: object) -> None:
    with pytest.raises(models.ConfigError) as excinfo:
        models.validate_effort(effort, "$.reasoning_effort")
    assert excinfo.value.path == "$.reasoning_effort"
    assert "不在允许集合内" in str(excinfo.value)


@pytest.mark.parametrize(
    "payload, needle",
    [
        ({**BASE, "extra": 1}, "未知键"), ({**BASE, "upgrades": []}, "未知键"), ({REVIEWER: BASE[REVIEWER]}, "缺少必需角色"),
        ({DEVELOPER: BASE[DEVELOPER]}, "缺少必需角色"), ([], "必须是对象"), (with_role(DEVELOPER, model="gpt-6"), "完整 ID"),
        (with_role(DEVELOPER, model="openai/"), "完整 ID"), (with_role(DEVELOPER, model=""), "非空字符串"),
        (with_role(DEVELOPER, model=" openai/gpt-6 "), "首尾空白"),
        (with_role(REVIEWER, reasoning_effort="turbo"), "不在允许集合内"),
        (with_role(REVIEWER, reasoning_effort="ultra"), "不在允许集合内"),
        (with_role(REVIEWER, reasoning_effort="none"), "不在允许集合内"),
        ({**BASE, DESIGNER: {"model": "inherit"}}, "缺少必需字段"),
        ({**BASE, DESIGNER: {"model": "inherit", "reasoning_effort": "high", "extra": 1}}, "未知键",),
        (with_role(REVIEWER, model="easyagy/gemini-4-neon-high"), "模型族"),
        (with_role(REVIEWER, model="easyagy/gemini-4-neon-none"), "模型族"),
        (with_role(REVIEWER, model="easyagy/gemini-4-neon-HIGH"), "模型族"),
        (with_role(REVIEWER, model="easyagy/-gemini"), "slug"),
        (with_role(REVIEWER, model="easyagy/ -gemini"), "空白或控制字符"),
        (with_role(REVIEWER, model="easyagy/gemini\x00x"), "空白或控制字符"),
        (with_role(DEVELOPER, model="easyagy/gemini-4-neon"), "easyagy"),
        (with_role(DEVELOPER, model="a/b\nmode: primary"), "空白或控制字符"),
        (with_role(DEVELOPER, model="a/b\x00"), "空白或控制字符"), (with_role(REVIEWER, model="a/b\u202e"), "空白或控制字符"),
    ],
    ids=[
        "unknown-top-level", "upgrades-key", "missing-reviewer", "missing-developer", "root-not-object",
        "model-without-provider", "model-empty-name", "model-empty", "model-whitespace", "effort-out-of-range",
        "effort-ultra", "effort-none", "designer-missing-field", "designer-unknown-key", "easyagy-effort-suffix",
        "easyagy-effort-suffix-none", "easyagy-effort-suffix-uppercase", "easyagy-slug-dash",
        "easyagy-slug-whitespace", "easyagy-slug-nul", "developer-easyagy", "model-newline", "model-nul",
        "model-bidi-control",
    ],
)
def test_invalid_configs_are_rejected(payload: object, needle: str) -> None:
    assert_config_rejected(payload, needle)


def test_config_error_exposes_path_and_message_without_values() -> None:
    with pytest.raises(models.ConfigError) as excinfo:
        models.validate_config({**BASE, "extra": "secret-value"})
    assert excinfo.value.path == "$"
    assert "未知键" in excinfo.value.message
    assert "secret-value" not in str(excinfo.value)


def test_validate_role_accepts_complete_role() -> None:
    models.validate_role(BASE[DEVELOPER], "$." + DEVELOPER, DEVELOPER)


@pytest.mark.parametrize(
    "text, needle", [('{"a": 1, "a": 2}', "重复键"), ('{"a": }', "JSON 无效"), ("", "JSON 无效"),],
    ids=["duplicate-key", "invalid-json", "empty"],
)
def test_invalid_json_text_is_rejected(text: str, needle: str) -> None:
    with pytest.raises(models.ConfigError) as excinfo:
        models.parse_json_text(text)
    assert needle in str(excinfo.value), str(excinfo.value)


def test_parse_json_text_returns_object() -> None:
    assert models.parse_json_text('{"a": 1}') == {"a": 1}


def test_deeply_nested_json_is_rejected_cleanly() -> None:
    with pytest.raises(models.ConfigError) as excinfo:
        models.parse_json_text("[" * 2000 + "]" * 2000)
    assert "JSON 嵌套过深" in str(excinfo.value)


def test_json_depth_limit_is_exact_and_ignores_brackets_inside_strings() -> None:
    depth = models.MAX_JSON_DEPTH
    expected = []
    for _ in range(depth - 1):
        expected = [expected]
    assert models.parse_json_text("[" * depth + "]" * depth) == expected
    with pytest.raises(models.ConfigError) as excinfo:
        models.parse_json_text("[" * (depth + 1) + "]" * (depth + 1))
    assert "JSON 嵌套过深" in str(excinfo.value)
    payload = '{"text": "%s"}' % ("[{" * (depth * 2))
    assert models.parse_json_text(payload)["text"] == "[{" * (depth * 2)


def test_real_skill_md_has_quoted_semver_version() -> None:
    text = (ROOT / "easydev" / "SKILL.md").read_text(encoding="utf-8")
    frontmatter = re.match(r"\A---\n(.*?)\n---\n", text, re.DOTALL)
    assert frontmatter, "真实 easydev/SKILL.md 缺少 YAML frontmatter"
    assert re.search(
        r'^metadata:\n  version: "[0-9]+\.[0-9]+\.[0-9]+"$', frontmatter.group(1), re.MULTILINE
    ), "真实 easydev/SKILL.md 的 metadata.version 须为带双引号的 X.Y.Z"
