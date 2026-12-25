from fastapi.testclient import TestClient
from starlette.requests import Request

from finrag import api
from finrag.limits import DAY, HOUR, Limiter, visitor


class Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def request(headers: dict[str, str], client: str = "10.0.0.1") -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "headers": raw, "client": (client, 1234)})


def test_visitor_is_the_address_added_by_the_last_proxy():
    # Une adresse ajoutée par le client lui-même ne doit pas lui donner un nouveau quota.
    assert visitor(request({"X-Forwarded-For": "1.2.3.4, 46.0.0.9"})) == "46.0.0.9"
    assert visitor(request({"X-Forwarded-For": "46.0.0.9"})) == "46.0.0.9"
    assert visitor(request({})) == "10.0.0.1"


def test_no_limit_by_default():
    limiter = Limiter(None, None)
    assert all(limiter.refusal("a") is None for _ in range(100))


def test_each_visitor_has_an_hourly_limit():
    clock = Clock()
    limiter = Limiter(per_hour=3, per_day=None, clock=clock)
    assert [limiter.refusal("a") for _ in range(3)] == [None, None, None]
    refusal = limiter.refusal("a")
    assert (
        refusal
        and "3 questions in the last hour" in refusal
        and "about 1 hour" in refusal
    )
    clock.now += 45 * 60
    assert "about 15 minutes" in limiter.refusal("a")
    assert limiter.refusal("b") is None  # un autre visiteur n'est pas touché
    clock.now += 15 * 60
    assert limiter.refusal("a") is None  # la fenêtre a glissé


def test_daily_cap_covers_everyone():
    clock = Clock()
    limiter = Limiter(per_hour=None, per_day=2, clock=clock)
    assert limiter.refusal("a") is None
    clock.now += 10 * HOUR
    assert limiter.refusal("b") is None
    refusal = limiter.refusal("c")
    assert refusal and "2 questions per day" in refusal and "14 hours" in refusal
    clock.now += DAY - 10 * HOUR
    assert limiter.refusal("c") is None  # la première question est sortie de la fenêtre


def test_refused_questions_are_not_counted():
    clock = Clock()
    limiter = Limiter(per_hour=1, per_day=None, clock=clock)
    limiter.refusal("a")
    for _ in range(5):
        assert limiter.refusal("a")
    clock.now += HOUR
    assert limiter.refusal("a") is None


def test_idle_visitors_are_forgotten():
    clock = Clock()
    limiter = Limiter(per_hour=5, per_day=1, clock=clock)
    limiter.refusal("a")
    limiter.refusal("b")  # refusé par le plafond du jour
    clock.now += HOUR
    limiter.refusal("c")
    assert "a" not in limiter.visitors and "b" not in limiter.visitors


def test_ask_answers_429_with_the_reason_when_over_the_limit(monkeypatch):
    monkeypatch.setattr(api, "limiter", Limiter(per_hour=0, per_day=None))
    # Le refus arrive avant toute recherche : un moteur vide suffit, sans charger l'index.
    api.app.dependency_overrides[api.get_engine] = lambda: None
    try:
        client = TestClient(api.app)
        response = client.post(
            "/api/ask", json={"question": "What was AMD's revenue in 2022?"}
        )
    finally:
        api.app.dependency_overrides.clear()
    assert response.status_code == 429
    assert "limit for this free demo" in response.json()["detail"]
