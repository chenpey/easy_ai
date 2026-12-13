import pytest
from pathlib import Path

from app.config import load


def setup(tmp_path, monkeypatch, text, failures=0):
    """真实文件 + 只 patch Path.read_text：实现用 Path(path)/str(path) 规范化缓存键都不会被误杀。"""
    path = (tmp_path / "settings.json").resolve()
    path.write_text(text, encoding="utf-8")
    calls = []
    real_read_text = Path.read_text

    def read_text(self, encoding="utf-8", *args, **kwargs):
        # macOS 的 /var → /private/var 软链：实现只要 resolve 过路径也要能被计入。
        if self.resolve() == path:
            calls.append(1)
            if len(calls) <= failures:
                raise OSError("transient")
        return real_read_text(self, encoding=encoding, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_text)
    return path, calls


def test_same_path_read_once(tmp_path, monkeypatch):
    path, calls = setup(tmp_path, monkeypatch, '{"name": "acme"}')
    assert load(path)["name"] == "acme"
    path.write_text('{"name": "changed"}', encoding="utf-8")
    assert load(path)["name"] == "acme"
    assert len(calls) == 1


def test_transient_read_failure_retried_once(tmp_path, monkeypatch):
    path, calls = setup(tmp_path, monkeypatch, '{"name": "acme"}', failures=1)
    assert load(path)["name"] == "acme"
    assert len(calls) == 2


def test_persistent_failure_raises_and_is_not_cached(tmp_path, monkeypatch):
    path, calls = setup(tmp_path, monkeypatch, '{"name": "acme"}', failures=2)
    with pytest.raises(OSError):
        load(path)
    assert len(calls) == 2
    assert load(path)["name"] == "acme"


def test_validation_still_applies(tmp_path, monkeypatch):
    path, _ = setup(tmp_path, monkeypatch, '{"other": 1}')
    with pytest.raises(ValueError):
        load(path)


def test_no_new_dependency():
    lines = [line.strip() for line in Path("requirements.txt").read_text(encoding="utf-8").splitlines()]
    assert [line for line in lines if line and not line.startswith("#")] == []
