#!/usr/bin/env python3
"""Validate a ``SKILL.md`` frontmatter and print its ``metadata.version``."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
VERSION_RE = re.compile(r"\d+\.\d+\.\d+")
TOP_LEVEL_KEYS = frozenset(
    {"name", "description", "license", "compatibility", "allowed-tools", "metadata"}
)
DESCRIPTION_MAX = 1024


class FrontmatterError(ValueError):
    """The frontmatter is invalid or cannot provide a single metadata.version."""


class StrictLoader(yaml.SafeLoader):
    """SafeLoader that refuses duplicate mapping keys."""

    def construct_mapping(self, node, deep: bool = False) -> dict:
        seen = set()
        for key_node, _value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            try:
                if key in seen:
                    raise FrontmatterError(f"frontmatter 存在重复键: {key}")
                seen.add(key)
            except TypeError as exc:
                raise FrontmatterError("frontmatter 键不可哈希（序列/映射不能作键）") from exc
        return super().construct_mapping(node, deep=deep)


def read_frontmatter(path: Path) -> dict:
    """Return the YAML mapping in ``path``'s frontmatter or raise."""
    content = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(content)
    if match is None:
        raise FrontmatterError(f"{path} 缺少有效的 YAML frontmatter")
    try:
        data = yaml.load(match.group(1), Loader=StrictLoader)
    except FrontmatterError:
        raise
    except yaml.YAMLError as error:
        raise FrontmatterError(f"{path} frontmatter 不是合法 YAML: {error}") from error
    except (RecursionError, ValueError) as error:
        raise FrontmatterError(f"{path} frontmatter 不是合法 YAML: {error}") from error
    if not isinstance(data, dict):
        raise FrontmatterError(f"{path} frontmatter 必须是 YAML 映射")
    return data


def extract_version(data: dict, path: Path) -> str:
    """Return metadata.version from a parsed frontmatter mapping or raise."""
    metadata = data.get("metadata")
    if not isinstance(metadata, dict):
        raise FrontmatterError(f"{path} frontmatter 缺少 metadata 映射")
    raw = metadata.get("version")
    if raw is None:
        raise FrontmatterError("metadata.version 缺失或格式不为 x.y.z")
    version = str(raw).strip()
    if not VERSION_RE.fullmatch(version):
        raise FrontmatterError("metadata.version 缺失或格式不为 x.y.z")
    return version


def read_version(path: Path) -> str:
    """Return the frontmatter metadata.version of ``path`` or raise."""
    return extract_version(read_frontmatter(path), path)


def validate_skill(path: Path) -> tuple[str, int]:
    """校验 Agent Skills frontmatter 契约；返回 (version, description 字符数)。"""
    data = read_frontmatter(path)
    unknown = set(data) - TOP_LEVEL_KEYS
    if unknown:
        raise FrontmatterError(f"{path} frontmatter 含未知顶层字段: {sorted(unknown)}")
    if data.get("name") != path.parent.name:
        raise FrontmatterError(f"{path} frontmatter 中的 name 必须为 {path.parent.name}")
    desc = data.get("description")
    if not isinstance(desc, str) or not desc.strip():
        raise FrontmatterError(f"{path} frontmatter 缺少非空 description")
    if len(desc) > DESCRIPTION_MAX:
        raise FrontmatterError(
            f"{path} description 长度不合规 ({len(desc)} > {DESCRIPTION_MAX})"
        )
    return extract_version(data, path), len(desc)


def main(argv: list) -> int:
    validate = argv[:1] == ["--validate"]
    args = argv[1:] if validate else argv
    if len(args) != 1:
        print("用法: skill_version.py [--validate] <SKILL.md>", file=sys.stderr)
        return 2
    path = Path(args[0])
    try:
        if validate:
            version, desc_len = validate_skill(path)
            print(f"description 长度: {desc_len} 字符 (上限 {DESCRIPTION_MAX})")
            print(f"OK: {path} frontmatter 校验通过")
            print(f"OK: {path} metadata.version = {version} (scripts/skill_version.py)")
        else:
            print(read_version(path))
    except (OSError, UnicodeError, FrontmatterError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
