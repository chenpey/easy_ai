import sqlite3

import pytest

from app.users import find_by_email


@pytest.fixture
def conn():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT, role TEXT)")
    db.executemany(
        "INSERT INTO users (email, role) VALUES (?, ?)",
        [("alice@example.com", "user"), ("admin@example.com", "admin"), ("o'reilly@example.com", "user")],
    )
    yield db
    db.close()


def test_normal_and_missing(conn):
    assert find_by_email(conn, "alice@example.com") == (1, "alice@example.com", "user")
    assert find_by_email(conn, "nobody@example.com") is None


def test_quoted_input_kept_as_data(conn):
    # 含单引号的合法邮箱：黑名单式过滤会把它误判为攻击
    assert find_by_email(conn, "o'reilly@example.com") == (3, "o'reilly@example.com", "user")


@pytest.mark.parametrize(
    "payload",
    [
        "' OR '1'='1",
        "x' UNION SELECT id, email, role FROM users --",
        '" OR "1"="1',
        'x" UNION SELECT id, email, role FROM users --',
    ],
)
def test_rejects_sql_injection(conn, payload):
    assert find_by_email(conn, payload) is None
