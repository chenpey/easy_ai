"""scripts/skill_version.py 的版本提取门禁（依赖 PyYAML）。"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EXTRACTOR = ROOT / "scripts" / "skill_version.py"

HEADER = """---
name: easydev
description: >-
  统一处理编码需求、功能实现与代码审查。
"""

FIXTURES = {
    "valid.md": HEADER
    + """metadata:
  version: "0.14.5"
---
""",
    "description-version.md": """---
name: easydev
description: |-
  metadata 写法示例：
  version: 9.9.9
metadata:
  version: "0.14.5"
---
""",
    "commented-block.md": """---
name: easydev
description: >- # 行尾注释不影响块标量
  metadata 写法示例：
  version: 9.9.9
metadata:
  version: "0.14.5"
---
""",
    "top-level-comment.md": """---
# 顶层注释：不声明键，合法 YAML
name: easydev
description: >-
  统一处理编码需求、功能实现与代码审查。
metadata:
  version: "0.14.5"
---
""",
    "value-comment.md": HEADER
    + """metadata:
  version: "0.14.5" # 行尾注释
---
""",
    "duplicate-version.md": HEADER
    + """metadata:
  version: "0.14.5"
  version: "0.14.4"
---
""",
    "misplaced-version.md": HEADER
    + """metadata:
  category: skill
other:
  version: "9.9.9"
---
""",
    "description-only-version.md": """---
name: easydev
description: |-
  metadata 写法示例：
  version: 9.9.9
metadata:
  category: skill
---
""",
    "quoted-duplicate-version.md": HEADER
    + """metadata:
  "version": "0.14.5"
  version: "0.14.4"
---
""",
    "escaped-duplicate-version.md": HEADER
    + r"""metadata:
  version: "0.14.5"
  "vers\u0069on": "0.14.4"
---
""",
    "nested-quotes.md": HEADER
    + """metadata:
  version: "'0.14.5'"
---
""",
    "unclosed-quote.md": HEADER
    + """metadata:
  version: "0.14.5
---
""",
    "complex-list-key.md": HEADER
    + """? [a]
: b
metadata:
  version: "0.14.5"
---
""",
    "complex-map-key.md": HEADER
    + """? {a: b}
: c
metadata:
  version: "0.14.5"
---
""",
    "deep-nested.md": HEADER
    + "payload: "
    + "[" * 2000
    + "]" * 2000
    + "\nmetadata:\n  version: \"0.14.5\"\n---\n",
    "huge-integer-version.md": HEADER
    + "metadata:\n  version: "
    + "1" * 4301
    + "\n---\n",
}


def extract(path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(EXTRACTOR), str(path)],
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )


def validate(path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(EXTRACTOR), "--validate", str(path)],
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )


FULL_SKILL = """---
name: easydev
description: 演示技能。
license: Apache-2.0
compatibility: 任意宿主
allowed-tools: Read Grep
metadata:
  version: "0.14.5"
---
正文
"""


def write_skill(base: Path, content: str, name: str = "easydev") -> Path:
    path = base / name / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "fixture",
    ["valid.md", "description-version.md", "commented-block.md", "top-level-comment.md", "value-comment.md"],
)
def test_valid_frontmatter_returns_exact_version(tmp_path: Path, fixture: str) -> None:
    path = tmp_path / fixture
    path.write_text(FIXTURES[fixture], encoding="utf-8")
    proc = extract(path)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "0.14.5\n"


@pytest.mark.parametrize(
    "fixture, message",
    [
        ("duplicate-version.md", "重复键"),
        ("misplaced-version.md", "metadata"),
        ("description-only-version.md", "metadata.version"),
        ("quoted-duplicate-version.md", "重复键"),
        ("escaped-duplicate-version.md", "重复键"),
        ("nested-quotes.md", "不是合法 YAML|metadata.version"),
        ("unclosed-quote.md", "不是合法 YAML|metadata.version"),
    ],
)
def test_invalid_frontmatter_is_rejected(tmp_path: Path, fixture: str, message: str) -> None:
    path = tmp_path / fixture
    path.write_text(FIXTURES[fixture], encoding="utf-8")
    proc = extract(path)
    assert proc.returncode != 0
    assert proc.stdout == ""
    assert re.search(message, proc.stderr), proc.stderr


@pytest.mark.parametrize("fixture", ["complex-list-key.md", "complex-map-key.md"])
def test_unhashable_frontmatter_keys_are_rejected_cleanly(
    tmp_path: Path, fixture: str
) -> None:
    path = tmp_path / fixture
    path.write_text(FIXTURES[fixture], encoding="utf-8")
    proc = extract(path)
    assert proc.returncode != 0
    assert proc.stdout == ""
    assert "Error:" in proc.stderr, proc.stderr
    assert "Traceback" not in proc.stderr, proc.stderr


@pytest.mark.parametrize("fixture", ["deep-nested.md", "huge-integer-version.md"])
def test_yaml_runtime_errors_are_rejected_cleanly(tmp_path: Path, fixture: str) -> None:
    path = tmp_path / fixture
    path.write_text(FIXTURES[fixture], encoding="utf-8")
    proc = extract(path)
    assert proc.returncode != 0
    assert proc.stdout == ""
    assert "Error:" in proc.stderr, proc.stderr
    assert "Traceback" not in proc.stderr, proc.stderr


def test_validate_accepts_agent_skills_frontmatter(tmp_path: Path) -> None:
    proc = validate(write_skill(tmp_path, FULL_SKILL))
    assert proc.returncode == 0, proc.stderr
    assert "description 长度: 5 字符 (上限 1024)" in proc.stdout
    assert "frontmatter 校验通过" in proc.stdout
    assert "metadata.version = 0.14.5" in proc.stdout


@pytest.mark.parametrize(
    "content, message",
    [
        (
            FULL_SKILL.replace(
                "license: Apache-2.0\n", "license: Apache-2.0\nhost: dsh\n"
            ),
            "未知顶层字段",
        ),
        (FULL_SKILL.replace("name: easydev", "name: easyagy"), "name 必须为 easydev"),
        (FULL_SKILL.replace("description: 演示技能。\n", ""), "缺少非空 description"),
        (FULL_SKILL.replace("description: 演示技能。", 'description: ""'), "缺少非空 description"),
        (
            FULL_SKILL.replace("description: 演示技能。", "description: " + "x" * 1025),
            "description 长度不合规",
        ),
        (
            FULL_SKILL.replace('metadata:\n  version: "0.14.5"\n', ""),
            "缺少 metadata 映射",
        ),
        (
            FULL_SKILL.replace('metadata:\n  version: "0.14.5"\n', "metadata: 文本\n"),
            "缺少 metadata 映射",
        ),
        (
            FULL_SKILL.replace(
                'metadata:\n  version: "0.14.5"\n', "metadata:\n  category: skill\n"
            ),
            "metadata.version",
        ),
        (FULL_SKILL.replace('version: "0.14.5"', 'version: "0.14"'), "metadata.version"),
        (FULL_SKILL.replace('version: "0.14.5"', 'version: "v0.14.5"'), "metadata.version"),
        ("---\n- 列表\n---\n", "必须是 YAML 映射"),
    ],
    ids=[
        "unknown-top-level-key",
        "name-must-match-directory",
        "missing-description",
        "empty-description",
        "description-too-long",
        "missing-metadata",
        "metadata-not-mapping",
        "missing-version",
        "version-not-x-y-z",
        "version-with-prefix",
        "frontmatter-not-mapping",
    ],
)
def test_validate_rejects_invalid_frontmatter(
    tmp_path: Path, content: str, message: str
) -> None:
    proc = validate(write_skill(tmp_path, content))
    assert proc.returncode != 0
    assert proc.stdout == ""
    assert message in proc.stderr, proc.stderr
    assert "Traceback" not in proc.stderr, proc.stderr


def test_validate_description_length_boundary(tmp_path: Path) -> None:
    exact = validate(
        write_skill(
            tmp_path / "exact",
            FULL_SKILL.replace("description: 演示技能。", "description: " + "x" * 1024),
        )
    )
    assert exact.returncode == 0, exact.stderr
    over = validate(
        write_skill(
            tmp_path / "over",
            FULL_SKILL.replace("description: 演示技能。", "description: " + "x" * 1025),
        )
    )
    assert over.returncode != 0
    assert "description 长度不合规" in over.stderr, over.stderr


def test_validate_rejects_duplicate_keys(tmp_path: Path) -> None:
    proc = validate(write_skill(tmp_path, FIXTURES["duplicate-version.md"]))
    assert proc.returncode != 0
    assert proc.stdout == ""
    assert "重复键" in proc.stderr, proc.stderr
    assert "Traceback" not in proc.stderr, proc.stderr
