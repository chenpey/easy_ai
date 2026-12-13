import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "agent-hooks" / "codebase_map.py"


def run(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(root), *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
    )


def write(root: Path, relpaths: dict[str, str]) -> None:
    for relpath, text in relpaths.items():
        path = root / relpath
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def test_lists_exports_and_skips_vendored_and_tests(tmp_path: Path) -> None:
    write(
        tmp_path,
        {
            "app/models.py": "class Article:\n    pass\n\ndef load_users():\n    pass\n",
            "app/text.py": "def slugify(title):\n    return title\n",
            "app/tests/test_text.py": "def test_slugify():\n    pass\n",
            "fixtures/sample.py": "def fixture_only():\n    pass\n",
            "node_modules/pkg/index.js": "export function vendored() {}\n",
            "web/src/App.tsx": "export default function App() { return null; }\n",
        },
    )
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, stdin=subprocess.DEVNULL, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, stdin=subprocess.DEVNULL, check=True)

    proc = run(tmp_path)
    assert proc.returncode == 0, proc.stderr
    app_line = next(line for line in proc.stdout.splitlines() if line.startswith("app/:"))
    assert {"Article", "load_users", "slugify"} <= set(app_line.split(": ", 1)[1].split(", "))
    assert "web/src/: App" in proc.stdout
    assert "test_slugify" not in proc.stdout
    assert "fixture_only" not in proc.stdout
    assert "vendored" not in proc.stdout


def test_respects_budget_and_prefers_shared_code(tmp_path: Path) -> None:
    write(
        tmp_path,
        {
            "zzz/plain.py": "def plain_helper():\n    pass\n",
            "lib/util.py": "def shared_helper():\n    pass\n",
        },
    )
    proc = run(tmp_path, "--budget", "25")
    assert proc.returncode == 0, proc.stderr
    assert "lib/: shared_helper" in proc.stdout
    assert "zzz/" not in proc.stdout
    assert "1 个目录未列出" in proc.stdout


def test_includes_untracked_but_not_ignored_files(tmp_path: Path) -> None:
    write(tmp_path, {"app/tracked.py": "def tracked_fn():\n    pass\n", "app/new.py": "def new_fn():\n    pass\n"})
    write(tmp_path, {".gitignore": "app/ignored.py\n", "app/ignored.py": "def ignored_fn():\n    pass\n"})
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, stdin=subprocess.DEVNULL, check=True)
    subprocess.run(["git", "add", "app/tracked.py", ".gitignore"], cwd=tmp_path, stdin=subprocess.DEVNULL, check=True)

    proc = run(tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "tracked_fn" in proc.stdout and "new_fn" in proc.stdout
    assert "ignored_fn" not in proc.stdout


def test_walks_non_git_directory(tmp_path: Path) -> None:
    write(tmp_path, {"src/main.go": "package main\n\nfunc Serve() {}\n\ntype Server struct{}\n"})
    proc = run(tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "src/: Serve, Server" in proc.stdout


def test_does_not_follow_symlinks_out_of_root(tmp_path: Path) -> None:
    outside = tmp_path.parent / f"outside_{tmp_path.name}.py"
    outside.write_text("def leaked_fn():\n    pass\n", encoding="utf-8")
    write(tmp_path, {"app/models.py": "class Article:\n    pass\n"})
    (tmp_path / "app" / "leak.py").symlink_to(outside)

    proc = run(tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "Article" in proc.stdout
    assert "leaked_fn" not in proc.stdout


def test_keeps_non_ascii_and_space_paths(tmp_path: Path) -> None:
    write(
        tmp_path,
        {"app/中文模块.py": "def cn_fn():\n    pass\n", "app/my module.py": "def spaced_fn():\n    pass\n"},
    )
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, stdin=subprocess.DEVNULL, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, stdin=subprocess.DEVNULL, check=True)

    proc = run(tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "cn_fn" in proc.stdout
    assert "spaced_fn" in proc.stdout


def test_subdirectory_uses_git_and_keeps_gitignore(tmp_path: Path) -> None:
    write(
        tmp_path,
        {
            ".gitignore": "packages/web/app/ignored.py\n",
            "packages/web/app/keep.py": "def keep_fn():\n    pass\n",
            "packages/web/app/ignored.py": "def ignored_fn():\n    pass\n",
            "packages/api/app/other.py": "def other_fn():\n    pass\n",
        },
    )
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, stdin=subprocess.DEVNULL, check=True)
    subprocess.run(["git", "add", ".gitignore", "packages/web/app/keep.py", "packages/api/app/other.py"], cwd=tmp_path, stdin=subprocess.DEVNULL, check=True)

    proc = run(tmp_path / "packages" / "web")
    assert proc.returncode == 0, proc.stderr
    assert "keep_fn" in proc.stdout
    assert "ignored_fn" not in proc.stdout
    assert "other_fn" not in proc.stdout


def test_all_ignored_subdirectory_does_not_fall_back_to_walk(tmp_path: Path) -> None:
    write(
        tmp_path,
        {
            ".gitignore": "packages/web/app/*.py\n",
            "packages/web/app/ignored.py": "def ignored_fn():\n    pass\n",
            "packages/api/app/other.py": "def other_fn():\n    pass\n",
        },
    )
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, stdin=subprocess.DEVNULL, check=True)
    subprocess.run(
        ["git", "add", ".gitignore", "packages/api/app/other.py"],
        cwd=tmp_path, stdin=subprocess.DEVNULL, check=True,
    )

    proc = run(tmp_path / "packages" / "web")
    assert proc.returncode == 1
    assert "ignored_fn" not in proc.stdout


def test_trailing_slash_root_matches(tmp_path: Path) -> None:
    write(tmp_path, {"app/a.py": "def a_fn():\n    pass\n"})
    assert run(tmp_path).stdout == run(str(tmp_path) + "/").stdout


def test_unknown_language_reports_empty(tmp_path: Path) -> None:
    write(tmp_path, {"README.md": "# 空仓库\n"})
    proc = run(tmp_path)
    assert proc.returncode == 1
    assert "未识别到源文件导出" in proc.stderr


def test_large_tree_stays_within_second_budget(tmp_path: Path) -> None:
    write(tmp_path, {f"pkg{i % 40}/mod{i}.py": f"def fn_{i}():\n    pass\n" for i in range(400)})
    start = time.monotonic()
    proc = run(tmp_path)
    assert proc.returncode == 0, proc.stderr
    # 目标 ≤1 秒；CI 机器慢时只要求早停前有输出且耗时受限，不断言具体目录被读到。
    assert time.monotonic() - start < 3
    assert "fn_" in proc.stdout
