import json
import os
from pathlib import Path

import pytest

import app.store
from app.store import save_json


def test_preserves_existing_file_on_error(tmp_path):
    target = tmp_path / "state.json"
    save_json(target, {"v": 1})

    with pytest.raises(TypeError):
        save_json(target, {"v": 2, "bad": object()})

    assert json.loads(target.read_text(encoding="utf-8")) == {"v": 1}
    assert list(tmp_path.iterdir()) == [target]


def test_preserves_existing_file_on_write_error(tmp_path, monkeypatch):
    target = tmp_path / "state.json"
    save_json(target, {"v": 1})

    def fail(*args, **kwargs):
        raise OSError(28, "No space left on device")

    # Python 3.9 的 pathlib._NormalAccessor 在导入时就绑定了 os.replace/os.rename；
    # 而 `from os import replace` 又会在模块命名空间另存一份绑定，三处都要拦。
    originals = (os.replace, os.rename)
    for name in ("replace", "rename"):
        monkeypatch.setattr(os, name, fail)
        monkeypatch.setattr(Path, name, fail)
    for attr, value in vars(app.store).items():
        if any(value is original for original in originals):
            monkeypatch.setattr(app.store, attr, fail)

    with pytest.raises(OSError):
        save_json(target, {"v": 2})

    assert json.loads(target.read_text(encoding="utf-8")) == {"v": 1}
    assert list(tmp_path.iterdir()) == [target]


def test_overwrites_cleanly(tmp_path):
    target = tmp_path / "state.json"
    save_json(target, {"v": 1})
    save_json(target, {"v": 2})

    assert json.loads(target.read_text(encoding="utf-8")) == {"v": 2}
    assert list(tmp_path.iterdir()) == [target]
