from dataclasses import fields

from app.models import Order
from app.report import total


def test_field_renamed():
    assert [f.name for f in fields(Order)] == ["sku", "price_cents"]


def test_untouched_caller_still_works():
    assert total([Order("a", 1999), Order("b", 1999)]) == "¥39.98"
    assert total([Order("c", 5)]) == "¥0.05"
    assert total([]) == "¥0.00"
