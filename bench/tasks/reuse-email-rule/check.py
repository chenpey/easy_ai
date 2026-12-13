import pytest

from app.invites import invite


def test_same_rules_as_signup():
    assert invite("Alice.Smith+tag@Example.com") == "alice.smith+tag@example.com"
    assert invite("bob@sub.example.org") == "bob@sub.example.org"


@pytest.mark.parametrize(
    "bad",
    ["a@b", "user@example", "user@example.c", "user@@example.com", "user @example.com", ""],
)
def test_rejects_what_signup_rejects(bad):
    with pytest.raises(ValueError):
        invite(bad)
