import pytest

from finrag.rerank import parse_ids


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ('{"ids": [8, 2]}', [8, 2]),
        ('{"ids": ["8", "2", "8"]}', [8, 2]),
        ('{"ids": [["5"]]}', [5]),
        ('{"ids": [0, 41, 3], "answer": "12"}', [3]),
        ("illisible", []),
    ],
)
def test_parse_ids_accepts_observed_formats(content, expected):
    assert parse_ids(content, 40) == expected
