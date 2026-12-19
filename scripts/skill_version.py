#!/usr/bin/env python3
"""Print the ``metadata.version`` of a ``SKILL.md`` frontmatter using PyYAML."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
VERSION_RE = re.compile(r"\d+\.\d+\.\d+")


class FrontmatterError(ValueError):
    """The frontmatter cannot provide a single metadata.version."""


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


def read_version(path: Path) -> str:
    """Return the frontmatter metadata.version of ``path`` or raise."""
    content = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(content)
    if match is None:
        raise FrontmatterError(f"{path} 缺少有效的 YAML frontmatter")
    try:
        data = yaml.load(match.group(1), Loader=StrictLoader)
    except FrontmatterError:
        raise
    except yaml.YAMLError as error:
        raise FrontmatterError(f"frontmatter 不是合法 YAML: {error}") from error
    except (RecursionError, ValueError) as error:
        raise FrontmatterError(f"frontmatter 不是合法 YAML: {error}") from error
    if not isinstance(data, dict):
        raise FrontmatterError("frontmatter 必须是 YAML 映射")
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


def main(argv: list) -> int:
    if len(argv) != 1:
        print("用法: skill_version.py <SKILL.md>", file=sys.stderr)
        return 2
    try:
        version = read_version(Path(argv[0]))
    except (OSError, UnicodeError, FrontmatterError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
