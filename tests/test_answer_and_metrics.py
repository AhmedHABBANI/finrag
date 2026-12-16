from finrag.answer import parse_answer
from finrag.bench import split_of
from finrag.evaluate import summarize


def test_parse_answer_accepts_fenced_json_and_skips_bad_citations():
    raw = (
        '```json\n{"abstain": false, "answer": "5%", '
        '"citations": [{"doc": "A", "page": "3"}, {"doc": "A"}]}\n```'
    )
    parsed = parse_answer(raw)
    assert parsed["answer"] == "5%"
    assert parsed["citations"] == [("A", 3)]
    assert not parsed["parse_error"]


def test_parse_answer_keeps_unstructured_text():
    parsed = parse_answer("It grew.")
    assert parsed["answer"] == "It grew."
    assert parsed["parse_error"]


def test_split_is_stable():
    assert split_of("3M") == split_of("3M")


def test_summary_counts_errors_and_abstentions_in_accuracy():
    base = {"type": "t", "split": "dev", "evidence_retrieved": True}
    rows = [base | {"outcome": o} for o in ("correct", "incorrect", "abstain", "error")]
    summary = summarize(rows)
    assert summary["accuracy"] == 0.25
    assert summary["accuracy_when_answered"] == 0.5
