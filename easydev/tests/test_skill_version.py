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
