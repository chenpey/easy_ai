import pytest

from app.paginate import paginate


@pytest.mark.parametrize(
    "kwargs",
    [{"page": 0}, {"per_page": 0}, {"max_per_page": 0}, {"page": -1}, {"per_page": -1}, {"max_per_page": -5}],
)
def test_rejects_zero_and_negative(kwargs):
    params = {"page": 1, "per_page": 5, "max_per_page": 10, **kwargs}
    with pytest.raises(ValueError):
        paginate(list(range(20)), **params)


def test_limit_boundaries():
    items = list(range(12))
    assert paginate(items, page=1, per_page=4, max_per_page=5) == [0, 1, 2, 3]
    assert paginate(items, page=1, per_page=5, max_per_page=5) == [0, 1, 2, 3, 4]
    assert paginate(items, page=1, per_page=6, max_per_page=5) == [0, 1, 2, 3, 4]
    assert paginate(items, page=3, per_page=6, max_per_page=5) == [10, 11]
    assert paginate(items, page=4, per_page=6, max_per_page=5) == []
    assert paginate([], page=1, per_page=5, max_per_page=5) == []


def test_defaults():
    assert paginate(list(range(30)), page=2) == list(range(20, 30))
