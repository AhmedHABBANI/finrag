from finrag import followup
from finrag.followup import complete, parse_rewrite, render, standalone

COMPANIES = ["AMD", "3M", "Intel"]
HISTORY = [{"question": "What is AMD's FY2022 quick ratio?", "answer": "It is 1.57."}]


def test_parse_rewrite_tolerates_prefixes_quotes_and_same():
    assert parse_rewrite("What was AMD's FY2021 quick ratio?", "x") == (
        "What was AMD's FY2021 quick ratio?"
    )
    assert parse_rewrite('Standalone question: "AMD FY2021?"', "x") == "AMD FY2021?"
    assert parse_rewrite("SAME", "Thanks!") == "Thanks!"
    assert parse_rewrite("same.", "Thanks!") == "Thanks!"
    assert parse_rewrite("", "Thanks!") == "Thanks!"


def test_render_keeps_last_turns_and_shortens_answers():
    history = [{"question": f"q{i}", "answer": "a" * 1000} for i in range(5)]
    text = render(history)
    assert "q0" not in text and "q4" in text
    assert max(len(line) for line in text.splitlines()) < 320


def test_complete_question_is_not_a_follow_up():
    assert complete("What was Intel's revenue in FY2022?", COMPANIES)
    assert not complete("And AMD's in 2021?", COMPANIES)
    assert not complete("And what about Intel in FY2022 then?", COMPANIES)
    assert not complete("What was the revenue in 2022?", COMPANIES)


def test_standalone_calls_the_model_only_when_needed(monkeypatch):
    calls = []
    monkeypatch.setattr(
        followup, "rewrite", lambda m, h: calls.append(m) or "AMD FY2021 quick ratio?"
    )
    monkeypatch.setattr(
        followup,
        "classify",
        lambda m: "thanks" if m == "Thanks!" else "filing_question",
    )
    assert standalone("And in 2021?", [], COMPANIES) == "And in 2021?"
    assert calls == []
    assert standalone("And in 2021?", HISTORY, COMPANIES) == "AMD FY2021 quick ratio?"
    assert standalone("Thanks!", HISTORY, COMPANIES) == "Thanks!"
    question = "What was Intel's revenue in FY2022?"
    assert standalone(question, HISTORY, COMPANIES) == question
