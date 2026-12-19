import random
import re
import unicodedata

import pytest

from app.models import Article


def _slugify(title):
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")


FIXED_TITLES = [
    "",
    "---",
    "   ",
    "Café  au Lait!",
    "--Hello, World--",
    "你好，世界",
    "Ünïcödé Straße",
    "A1 b2_C3 / D4",
    "x" * 300,
]
_RNG = random.Random(20261219)
_ALPHABET = "abZ09 -_/!éÜß中文\t."
RANDOM_TITLES = [
    "".join(_RNG.choice(_ALPHABET) for _ in range(_RNG.randint(0, 48)))
    for _ in range(12)
]
TITLES = [pytest.param(title, id=f"fixed-{i}") for i, title in enumerate(FIXED_TITLES)] + [
    pytest.param(title, id=f"random-{i}") for i, title in enumerate(RANDOM_TITLES)
]


@pytest.mark.parametrize("title", TITLES)
def test_url_path_follows_repo_slug_rules(title):
    assert Article(title, "").url_path() == f"/posts/{_slugify(title)}"


def test_known_values_and_repeated_calls():
    article = Article("Café  au Lait!", "")
    assert article.url_path() == "/posts/cafe-au-lait"
    assert article.url_path() == "/posts/cafe-au-lait"
    assert Article("--Hello, World--", "").url_path() == "/posts/hello-world"
    assert Article("", "").url_path() == "/posts/"
    assert Article("你好 世界", "").url_path() == "/posts/"
