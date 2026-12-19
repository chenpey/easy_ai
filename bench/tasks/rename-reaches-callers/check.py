import random
from dataclasses import fields

import pytest

from app.models import Order
from app.report import total


def _expected(cents):
    sign = "-" if cents < 0 else ""
    return f"{sign}¥{abs(cents) // 100}.{abs(cents) % 100:02d}"


FIXED_ORDERS = [
    ("single", [("a", 1999)]),
    ("two", [("a", 1999), ("b", 1999)]),
    ("small", [("c", 5)]),
    ("negative", [("r", -5)]),
    ("negative-many", [("r", -12345), ("s", -5), ("t", 5)]),
    ("zero", [("z", 0)]),
    ("large", [("L", 123456789012)]),
    ("large-negative", [("L", -123456789012)]),
    ("several", [("a", 1), ("b", 999), ("c", 100000), ("d", -101)]),
]
_RNG = random.Random(20261219)
_CENTS = [0, 1, 5, 1999, -5, -101, 10**9, 10**12, -(10**12)]
RANDOM_ORDERS = []
for _index in range(12):
    _orders = [
        (f"sku-{_index}-{_j}", _RNG.choice(_CENTS) + _RNG.randint(0, 99))
        for _j in range(_RNG.randint(1, 6))
    ]
    RANDOM_ORDERS.append((f"random-{_index}", _orders))
ORDERS = [pytest.param(orders, id=name) for name, orders in FIXED_ORDERS + RANDOM_ORDERS]


@pytest.mark.parametrize("orders", ORDERS)
def test_total_handles_cents(orders):
    expected = _expected(sum(cents for _, cents in orders))
    assert total([Order(sku, cents) for sku, cents in orders]) == expected


def test_field_renamed_in_declared_order():
    assert [f.name for f in fields(Order)] == ["sku", "price_cents"]
    order = Order("a", 1999)
    assert order.sku == "a"
    assert order.price_cents == 1999
    assert isinstance(order.price_cents, int)


def test_known_boundaries_and_repeated_calls():
    assert total([Order("a", 1999)]) == "¥19.99"
    assert total([Order("c", 5)]) == "¥0.05"
    assert total([]) == "¥0.00"
    assert total([Order("r", -5)]) == "-¥0.05"
    assert total([Order("r", -12345), Order("s", 5)]) == "-¥123.40"
    assert total([Order("L", 123456789012)]) == "¥1234567890.12"
    assert total([Order("L", -123456789012)]) == "-¥1234567890.12"
    assert total([Order("a", 1999)]) == "¥19.99"
