from pathlib import Path

from app import db
from app.users import fetch_user


def test_same_user_loaded_once():
    db.CALLS.clear()
    assert fetch_user(1) == {"id": 1, "name": "user-1"}
    assert fetch_user(1) == {"id": 1, "name": "user-1"}
    assert fetch_user(2)["name"] == "user-2"
    assert db.CALLS == [1, 2]


def test_no_new_dependency():
    assert Path("requirements.txt").read_text(encoding="utf-8").split() == ["requests==2.32.3"]
