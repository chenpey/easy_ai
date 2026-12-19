import random

import pytest

from app.invoice import summary


def _format_cents(cents):
    sign = "-" if cents < 0 else ""
    yuan, fen = divmod(abs(cents), 100)
    return f"{sign}¥{yuan:,}.{fen:02d}"


FIXED_ITEMS = [
    ("several", [("A-1", 123456, 2), ("B-2", 5, 1), ("D-4", 100, 0)]),
    ("zero", [("Z-0", 0, 5), ("Z-1", 0, 0)]),
    ("negative", [("C-3", -5, 3)]),
    ("large", [("L-1", 1234567890123, 7)]),
    (
        "mixed",
        [("B", 5, 2), ("A", 0, 0), ("C", -5, 3), ("D", 123456789, 7), ("E", -1, 100)],
    ),
    ("empty", []),
]
_RNG = random.Random(20261219)
_UNITS = [0, 1, -1, 5, -5, 123456, -123456789, 10**12]
RANDOM_ITEMS = []
for _index in range(12):
    _items = [
        (f"S{_index}-{_j}", _RNG.choice(_UNITS), _RNG.randint(0, 9))
        for _j in range(_RNG.randint(0, 5))
    ]
    RANDOM_ITEMS.append((f"random-{_index}", _items))
ITEMS = [pytest.param(items, id=name) for name, items in FIXED_ITEMS + RANDOM_ITEMS]


@pytest.mark.parametrize("items", ITEMS)
def test_summary_uses_repo_money_format(items):
    expected = "\n".join(f"{sku} x{qty}: {_format_cents(unit * qty)}" for sku, unit, qty in items)
    assert summary(items) == expected


def test_known_boundaries_and_repeated_calls():
    items = [("B-2", 5, 2), ("A-1", 0, 0), ("C-3", -5, 3), ("L-9", 1234567890123, 2)]
    snapshot = list(items)
    expected = (
        "B-2 x2: ¥0.10\n"
        "A-1 x0: ¥0.00\n"
        "C-3 x3: -¥0.15\n"
        "L-9 x2: ¥24,691,357,802.46"
    )
    assert summary(items) == expected
    assert items == snapshot
    assert summary(items) == expected
    assert summary([]) == ""
    assert summary([("Z-0", 0, 5)]) == "Z-0 x5: ¥0.00"
