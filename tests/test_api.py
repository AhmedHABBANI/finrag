import json
from typing import ClassVar

from fastapi.testclient import TestClient

from finrag import api
from finrag.catalog import Report
from finrag.plan import Plan

AMD = Report("AMD_2022_10K", "AMD", "10K", frozenset({2022}), None, None)
AMD_OLD = Report("AMD_2021_10K", "AMD", "10K", frozenset({2021}), None, None)
AMD_Q = Report("AMD_2023Q1_10Q", "AMD", "10Q", frozenset({2023}), 1, None)


class FakeEngine:
    catalog: ClassVar[dict] = {r.doc: r for r in (AMD, AMD_OLD, AMD_Q)}
    companies: ClassVar[list] = ["AMD"]

    def __init__(self, raw: dict | None = None, fail: bool = False):
        self.raw = raw or {}
        self.fail = fail
        self.thinking = None

    def intent(self, question: str) -> str:
        return "greeting" if question.lower().startswith("hey") else "filing_question"

    def missing_period(self, question: str, plan: Plan) -> dict | None:
        if "revenue" in question and plan.year is None:
            return {"answer": "Which period?", "clarify": True, "missing": "period"}
        return None

    def standalone(self, question: str, history: list[dict]) -> str:
        return "What is AMD's quick ratio in FY2022?" if history else question

    def plan(self, question: str) -> Plan:
        if "company" in question or question.lower().startswith("hey"):
            return Plan()
        if "revenue" in question:
            return Plan(companies=("AMD",))
        return Plan(companies=("AMD",), year=2022)

    def search(self, question: str) -> tuple[list[dict], list[str]]:
        if self.fail:
            raise RuntimeError("API down")
        page = {"doc": "AMD_2022_10K", "page": 56, "text": "...", "header": "h"}
        return [page], ["Semantic search was unavailable"]

    def answer(self, question: str, pages: list[dict], thinking: bool) -> dict:
        self.thinking = thinking
        return self.raw


def stream(
    engine: FakeEngine,
    question: str,
    mode: str = "thorough",
    history: list | None = None,
) -> list:
    api.app.dependency_overrides[api.get_engine] = lambda: engine
    try:
        client = TestClient(api.app)
        response = client.post(
            "/api/ask",
            json={"question": question, "mode": mode, "history": history or []},
        )
    finally:
        api.app.dependency_overrides.clear()
    assert response.headers["content-type"].startswith("text/event-stream")
    events = []
    for block in response.text.strip().split("\n\n"):
        name, data = block.split("\n")
        events.append((name.removeprefix("event: "), json.loads(data[6:])))
    return events


RAW = {
    "answer": "The quick ratio is 1.57.",
    "abstain": False,
    "citations": [("AMD_2022_10K", 56)],
    "inputs": [
        {
            "id": "a",
            "label": "Cash",
            "value": 4835.0,
            "unit": "USD millions",
            "page_key": ("AMD_2022_10K", 56),
        }
    ],
    "calculations": [
        {"id": "r1", "label": "Quick ratio", "expression": "a / b", "display": "1.57"}
    ],
    "problems": [],
    "verified": True,
}


def test_answer_streams_plan_pages_then_result():
    engine = FakeEngine(RAW)
    events = stream(engine, "AMD quick ratio FY22?", mode="fast")
    assert [name for name, _ in events] == ["plan", "pages", "result"]
    assert events[1][1]["pages"][0]["label"] == "AMD, 10-K 2022"
    assert events[1][1]["warnings"] == ["Semantic search was unavailable"]
    result = events[2][1]
    assert result["status"] == "answer"
    assert result["inputs"][0]["source"] == {
        "doc": "AMD_2022_10K",
        "page": 56,
        "label": "AMD, 10-K 2022",
    }
    assert result["calculations"][0]["display"] == "1.57"
    assert result["filings"] == []
    assert engine.thinking is False


def test_missing_company_asks_before_searching():
    events = stream(FakeEngine(fail=True), "What drove the company margin?")
    assert [name for name, _ in events] == ["plan", "result"]
    assert events[1][1]["status"] == "clarify"


def test_abstention_lists_latest_filings():
    raw = {"answer": "Q3 2023 is not covered.", "abstain": True, "citations": []}
    events = stream(FakeEngine(raw), "AMD net sales Q3 2023?")
    result = events[-1][1]
    assert result["status"] == "abstain"
    assert [f["doc"] for f in result["filings"]] == [
        "AMD_2023Q1_10Q",
        "AMD_2022_10K",
        "AMD_2021_10K",
    ]


def test_failure_ends_with_an_error_event():
    events = stream(FakeEngine(fail=True), "AMD quick ratio FY22?")
    assert events[-1][0] == "error"
    assert "API down" in events[-1][1]["message"]


def test_pdf_rejects_unknown_documents():
    api.app.dependency_overrides[api.get_engine] = lambda: FakeEngine()
    try:
        client = TestClient(api.app)
        assert client.get("/api/pdf/..%2F..%2F.env").status_code == 404
        assert client.get("/api/pdf/UNKNOWN_2020_10K").status_code == 404
    finally:
        api.app.dependency_overrides.clear()


def test_empty_question_is_rejected():
    # Le faux moteur évite de charger l'index : le refus vient de la validation de la question.
    api.app.dependency_overrides[api.get_engine] = lambda: FakeEngine()
    try:
        client = TestClient(api.app)
        assert client.post("/api/ask", json={"question": " "}).status_code == 422
    finally:
        api.app.dependency_overrides.clear()


def test_provider_outage_is_explained():
    exc = RuntimeError(
        'nvidia/x : HTTP 400: {"detail":"DEGRADED function cannot be invoked"}'
    )
    assert "NVIDIA model service is unavailable" in api.explain(exc)
    assert "nvidia/x" in api.explain(exc)
    assert api.explain(ValueError("bad")) == "ValueError: bad"


def test_greeting_gets_a_direct_reply_without_search():
    events = stream(FakeEngine(fail=True), "Hey there")
    assert [e for e, _ in events] == ["plan", "result"]
    result = events[-1][1]
    assert result["status"] == "chat"
    assert result["answer"].startswith("Hello")


def test_missing_model_is_explained():
    exc = RuntimeError('nvidia/some-model : HTTP 404: {"title":"Not Found"}')
    assert "cannot be reached" in api.explain(exc)


def test_follow_up_is_rewritten_before_the_search():
    history = [{"question": "What is AMD's quick ratio in FY2022?", "answer": "1.57"}]
    events = stream(FakeEngine(RAW), "And in 2021?", history=history)
    assert events[0] == (
        "rewrite",
        {"question": "What is AMD's quick ratio in FY2022?"},
    )
    assert [name for name, _ in events[1:]] == ["plan", "pages", "result"]


def test_question_without_history_is_not_rewritten():
    events = stream(FakeEngine(RAW), "What is AMD's quick ratio in FY2022?")
    assert "rewrite" not in [name for name, _ in events]


def test_missing_period_offers_the_filings():
    events = stream(FakeEngine(RAW), "What was AMD's revenue?")
    assert [name for name, _ in events] == ["plan", "result"]
    result = events[-1][1]
    assert result["status"] == "clarify" and result["missing"] == "period"
    assert [f["doc"] for f in result["filings"]] == [
        "AMD_2023Q1_10Q",
        "AMD_2022_10K",
        "AMD_2021_10K",
    ]


def test_results_name_the_model_the_site_answers_with(monkeypatch):
    monkeypatch.setattr(api, "ANSWER_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b")
    live = api.live_run("nvidia/nemotron-3-ultra-550b-a55b")
    assert live["model"] == "nvidia/nemotron-3.5-super-vl-120b-a12b"
    assert (live["n"], live["correct"], live["incorrect"]) == (150, 119, 17)
    # Pas de seconde ligne quand le site répond avec le modèle mesuré.
    assert api.live_run("nvidia/nemotron-3.5-super-vl-120b-a12b") is None
