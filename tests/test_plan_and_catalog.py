import pytest

from finrag.catalog import parse, prefix_of
from finrag.plan import Plan, latest_year, match_company, named_companies, parse_plan

COMPANIES = {
    "MCDONALDS": "McDonalds",
    "PG_E": "PG&E",
    "JPMORGAN": "JPMorgan",
    "INTEL": "Intel",
}


@pytest.mark.parametrize(
    ("doc", "kind", "years", "quarter", "date"),
    [
        ("MCDONALDS_8K_dated-2023-01-06", "8K", {2023}, None, "2023-01-06"),
        ("PG_E_2023_EARNINGS-dated-2023-06-01", "EARNINGS", {2023}, None, "2023-06-01"),
        ("JPMORGAN_2021Q1_10Q", "10Q", {2021}, 1, None),
        ("INTEL_2023_8K_dated-2022-11-22", "8K", {2022, 2023}, None, "2022-11-22"),
        ("INTEL_2018_10K", "10K", {2018}, None, None),
    ],
)
def test_parse_report_names(doc, kind, years, quarter, date):
    report = parse(doc, COMPANIES)
    assert (report.kind, report.years, report.quarter, report.date) == (
        kind,
        frozenset(years),
        quarter,
        date,
    )


def test_prefix_keeps_underscores_and_digits():
    assert prefix_of("JOHNSON_JOHNSON_2022_10K") == "JOHNSON_JOHNSON"
    assert prefix_of("3M_2018_10K") == "3M"


def test_plan_ignores_unknown_companies_and_bad_values():
    plan = parse_plan(
        '{"companies": ["Intel", "Nokia"], "fiscal_year": "2018", "quarter": null, '
        '"kinds": "10K", "queries": ["a", 3]}',
        ["Intel"],
    )
    assert plan == Plan(companies=("Intel",), year=2018, queries=("a",))
    assert parse_plan("no json", ["Intel"]) == Plan()


def test_plan_prefers_matching_period_and_kind():
    plan = Plan(year=2021, quarter=1, kinds=("10Q",))
    right = parse("JPMORGAN_2021Q1_10Q", COMPANIES)
    assert plan.weight(right) > plan.weight(parse("JPMORGAN_2021Q2_10Q", COMPANIES))
    assert plan.weight(right) > plan.weight(parse("INTEL_2018_10K", COMPANIES))


def test_named_companies_ignores_case_and_punctuation():
    names = ["PepsiCo", "Coca-Cola", "Block"]
    assert named_companies("What is Coca Cola's margin vs Pepsico's?", names) == [
        "PepsiCo",
        "Coca-Cola",
    ]
    assert named_companies("Was a blockade reported?", names) == []


@pytest.mark.parametrize(
    ("question", "year"),
    [
        ("FY2017 - FY2019 3 year average", 2019),
        ("as of the FY22 for AMD", 2022),
        ("As of Q2'2023, is it", 2023),
        ("as of FY2023Q1", 2023),
        ("assets of 120225 in total", None),
        ("Is it growing?", None),
    ],
)
def test_latest_year(question, year):
    assert latest_year(question) == year


def test_short_company_names():
    names = [
        "MGM Resorts",
        "American Express",
        "American Water Works",
        "Lockheed Martin",
    ]
    assert named_companies("EBITDAR for MGM during FY2022", names) == ["MGM Resorts"]
    assert match_company("Lockheed", names) == ["Lockheed Martin"]
    assert match_company("American", names) == []
    assert match_company("JPM", ["JPMorgan", "3M"]) == ["JPMorgan"]
    assert match_company("Tesla", names) == []
    assert match_company(None, names) == []
