import pytest

from finrag.calc import evaluate
from finrag.numbers import on_page, unsupported_numbers
from finrag.plan import Plan
from finrag.reliable import check, missing_detail, number

PAGES = [
    {
        "doc": "A",
        "page": 1,
        "text": "Net sales 34,229 32,765\nCapital expenditures (1,749)",
    },
    {"doc": "A", "page": 2, "text": "Employees 92,000"},
]


def reply(**changes):
    return {
        "status": "answer",
        "inputs": [
            {"id": "a", "value": -1749, "doc": "A", "page": 1},
            {"id": "b", "value": "34,229", "doc": "A", "page": 1},
        ],
        "calculations": [{"id": "r1", "expression": "abs(a) / b * 100", "decimals": 1}],
        "answer": "Capex was {r1}% of net sales of $34,229 million in 2022.",
        "citations": [],
    } | changes


def test_code_computes_and_fills_the_answer():
    result = check(reply(), PAGES)
    assert result["answer"] == "Capex was 5.1% of net sales of $34,229 million in 2022."
    assert result["problems"] == []
    assert result["citations"] == [("A", 1)]


def test_figure_absent_from_pages_is_reported():
    bad = [{"id": "a", "value": 1750, "doc": "A", "page": 1}]
    result = check(
        reply(inputs=bad, calculations=[], answer="It was $1,750 million."), PAGES
    )
    assert any("not printed" in p for p in result["problems"])


def test_wrong_page_is_corrected_when_unambiguous():
    moved = [{"id": "a", "value": 92000, "doc": "A", "page": 1}]
    result = check(reply(inputs=moved, calculations=[], answer="92,000 people."), PAGES)
    assert result["citations"] == [("A", 2)]
    assert result["problems"] == []


def test_figure_computed_by_the_model_is_reported():
    result = check(reply(answer="Capex was 6.2% of sales, {r9}."), PAGES)
    assert len(result["problems"]) == 2


def test_abstention_needs_no_citation():
    result = check({"status": "abstain", "answer": "No FY2009 filing."}, PAGES)
    assert result["abstain"]
    assert result["problems"] == []


@pytest.mark.parametrize(
    "bad", ["__import__('os')", "a.b", "a ** 9", "1 / 0", "z + 1", "'x'", ""]
)
def test_unsafe_or_invalid_expressions_are_rejected(bad):
    with pytest.raises(ValueError):
        evaluate(bad, {"a": 1.0})


def test_evaluate():
    assert evaluate("365 * (a + b) / 2 / max(a, b)", {"a": 1, "b": 3}) == pytest.approx(
        243.33, 0.01
    )


def test_numbers():
    assert on_page(-1577, "capex (1, 577)")
    assert not on_page(57, "capex (1,577)")
    assert number("(1,577)") == -1577
    assert unsupported_numbers("$8.7 billion in 2018, 3 segments", {8738.0}) == []
    assert unsupported_numbers("margin of 12.4%", {8738.0}) == ["12.4"]


def test_missing_detail():
    assert missing_detail(Plan(companies=("3M",))) is None
    assert missing_detail(Plan(named_company="Tesla"))["abstain"]
    assert missing_detail(Plan())["clarify"]
