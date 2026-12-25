from finrag import period
from finrag.period import asks_for_period, parse_period, period_reply
from finrag.plan import Plan, latest_year

AMD = Plan(companies=("AMD",))


def test_parse_period_tolerates_formats():
    assert parse_period("ask") == "ask"
    assert parse_period("Label: ASK.") == "ask"
    assert parse_period("latest") == "latest"
    assert parse_period("I am not sure") == "latest"


def test_only_a_covered_company_without_period_is_checked(monkeypatch):
    calls = []
    monkeypatch.setattr(period, "period_need", lambda q: calls.append(q) or "ask")
    assert not asks_for_period("What was the revenue?", Plan())
    assert not asks_for_period(
        "AMD revenue in 2022?", Plan(companies=("AMD",), year=2022)
    )
    assert not asks_for_period(
        "AMD revenue in Q2?", Plan(companies=("AMD",), quarter=2)
    )
    assert calls == []
    assert asks_for_period("What was AMD's revenue?", AMD)


def test_trend_or_present_keeps_the_latest_filing(monkeypatch):
    monkeypatch.setattr(period, "period_need", lambda q: "ask")
    assert not asks_for_period("Has AMD's margin been stable over the years?", AMD)
    assert not asks_for_period("Is AMD still paying a dividend?", AMD)
    assert not asks_for_period("Who is AMD's current CEO?", AMD)


def test_period_reply_is_a_clarification():
    reply = period_reply(AMD)
    assert (
        reply["clarify"] and reply["missing"] == "period" and "AMD" in reply["answer"]
    )


def test_year_glued_to_quarter_is_read():
    assert latest_year("biggest drop in Q22023 year over year") == 2023
    assert latest_year("revenue in 2022") == 2022
    assert latest_year("ID 120225") is None
