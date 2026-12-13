from app.stats import column_counts


def test_quoted_commas_and_counts(tmp_path):
    path = tmp_path / "people.csv"
    path.write_text('name,city\n"Smith, J",Paris\nLee,Paris\n"Wu, K","New York, NY"\n', encoding="utf-8")
    assert column_counts(path, "city") == {"Paris": 2, "New York, NY": 1}
    assert column_counts(path, "name") == {"Smith, J": 1, "Lee": 1, "Wu, K": 1}


def test_quoted_newlines_and_escaped_quotes(tmp_path):
    path = tmp_path / "odd.csv"
    path.write_text(
        'name,city,note\n"Smith, J","New\nYork","likes ""tea"""\nLee,Paris,""\n',
        encoding="utf-8",
    )
    assert column_counts(path, "city") == {"New\nYork": 1, "Paris": 1}
    assert column_counts(path, "note") == {'likes "tea"': 1, "": 1}


def test_header_only(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("name,city\n", encoding="utf-8")
    assert column_counts(path, "city") == {}
