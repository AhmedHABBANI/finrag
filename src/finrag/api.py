"""API web : suit chaque étape d'une réponse, sert les PDF et les résultats enregistrés.

Lancer : uv run uvicorn finrag.api:app --port 8000
"""

import json
import os
import threading
import time
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, StringConstraints

from finrag.bench import load_questions
from finrag.catalog import Report
from finrag.config import ANSWER_MODEL, BENCH, RESULTS
from finrag.followup import standalone
from finrag.intent import classify, early_reply
from finrag.limits import from_env, visitor
from finrag.period import missing_period
from finrag.plan import Plan, make_plan
from finrag.reliable import reliable_answer
from finrag.search import Searcher

K = 15  # pages données au modèle, comme dans l'évaluation
KINDS = {
    "10K": "10-K",
    "ANNUALREPORT": "Annual report",
    "10Q": "10-Q",
    "8K": "8-K",
    "EARNINGS": "Earnings release",
}


def label(report: Report) -> str:
    """Nom court d'un rapport pour l'interface, par exemple « AMD, 10-K 2022 »."""
    period = "/".join(str(y) for y in sorted(report.years))
    if report.quarter:
        period += f" Q{report.quarter}"
    if report.date:
        period = report.date
    return f"{report.company}, {KINDS[report.kind]} {period}"


def recency(report: Report) -> tuple:
    return max(report.years), report.quarter or 5, report.date or ""


class Engine:
    """Recherche et réponse, chargées une seule fois. Remplacé par un faux dans les tests."""

    def __init__(self) -> None:
        self.searcher = Searcher("rerank", fallback=True)
        self.catalog = self.searcher.catalog
        self.companies = self.searcher.companies

    def plan(self, question: str) -> Plan:
        return make_plan(question, self.companies)

    def intent(self, question: str) -> str:
        return classify(question)

    def missing_period(self, question: str, plan: Plan) -> dict | None:
        return missing_period(question, plan)

    def standalone(self, question: str, history: list[dict]) -> str:
        return standalone(question, history, self.companies)

    def search(self, question: str) -> tuple[list[dict], list[str]]:
        """Pages trouvées, et les étapes de recherche qui ont échoué sans bloquer la réponse."""
        pages = self.searcher.search(question, K)
        warnings = []
        if question in self.searcher.semantic_failures:
            warnings.append(
                "Semantic search was unavailable (the NVIDIA embedding service failed): "
                "keyword search only, so the answer may be less accurate."
            )
        if question in self.searcher.rerank_failures:
            warnings.append("Reranking failed: pages are in their first-pass order.")
        return pages, warnings

    def answer(self, question: str, pages: list[dict], thinking: bool) -> dict:
        return reliable_answer(question, pages, ANSWER_MODEL, thinking=thinking)


_lock = threading.Lock()
_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    with _lock:
        if _engine is None:
            _engine = Engine()
    return _engine


EngineDep = Annotated[Engine, Depends(get_engine)]

app = FastAPI(title="finrag")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("FINRAG_WEB_ORIGIN", "http://localhost:3000").split(
        ","
    ),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class Exchange(BaseModel):
    """Un échange précédent de la conversation : la question telle que comprise, la réponse."""

    question: str = Field(max_length=1000)
    answer: str = Field(max_length=4000)


class Ask(BaseModel):
    # « Nike » ou « hi » suffisent dans une conversation ; un message vide est refusé.
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]
    mode: Literal["thorough", "fast"] = "thorough"
    history: list[Exchange] = Field(default=[], max_length=10)


def event(name: str, data: object) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def page_view(page: dict, catalog: dict[str, Report]) -> dict:
    return {
        "doc": page["doc"],
        "page": page["page"],
        "label": label(catalog[page["doc"]]),
    }


def result_view(raw: dict, catalog: dict[str, Report]) -> dict:
    """Ne garde que ce que l'interface affiche, avec un nom lisible pour chaque rapport."""

    def source(doc: str, page: int) -> dict:
        name = label(catalog[doc]) if doc in catalog else doc
        return {"doc": doc, "page": page, "label": name}

    inputs = []
    for item in raw.get("inputs", []):
        key = item.get("page_key")
        inputs.append(
            {
                "id": item["id"],
                "label": str(item.get("label") or item["id"]),
                "value": item["value"],
                "unit": str(item.get("unit") or ""),
                "source": source(*key) if key else None,
            }
        )
    calculations = [
        {
            "id": c["id"],
            "label": str(c.get("label") or c["id"]),
            "expression": str(c.get("expression") or ""),
            "display": c["display"],
            "unit": str(c.get("unit") or ""),
        }
        for c in raw.get("calculations", [])
    ]
    return {
        "status": "chat"
        if raw.get("chat")
        else "clarify"
        if raw.get("clarify")
        else "abstain"
        if raw.get("abstain")
        else "answer",
        "answer": raw.get("answer", ""),
        "inputs": inputs,
        "calculations": calculations,
        "citations": [source(d, p) for d, p in raw.get("citations", [])],
        "verified": raw.get("verified", True),
        "problems": raw.get("problems", []),
        "missing": raw.get("missing"),
    }


def period_choices(plan: Plan, catalog: dict[str, Report], n: int = 5) -> list[dict]:
    """Rapports proposés quand la période manque : les rapports annuels les plus récents, puis
    le dernier rapport trimestriel ou ponctuel s'il est plus récent qu'eux."""
    reports = sorted(
        (r for r in catalog.values() if r.company in plan.companies),
        key=recency,
        reverse=True,
    )
    # Un 10-K et un rapport annuel de la même année : on ne propose que le premier.
    by_year: dict[int, Report] = {}
    for r in reports:
        if r.kind in ("10K", "ANNUALREPORT"):
            current = by_year.get(max(r.years))
            if current is None or (current.kind != "10K" and r.kind == "10K"):
                by_year[max(r.years)] = r
    annual = [by_year[y] for y in sorted(by_year, reverse=True)][:n]
    newer = [r for r in reports if r not in annual][:1]
    if newer and annual and recency(newer[0]) <= recency(annual[0]):
        newer = []
    return [{"doc": r.doc, "label": label(r)} for r in newer + annual][:n]


def latest_filings(plan: Plan, catalog: dict[str, Report], n: int = 3) -> list[dict]:
    reports = [r for r in catalog.values() if r.company in plan.companies]
    reports.sort(key=recency, reverse=True)
    return [{"doc": r.doc, "label": label(r)} for r in reports[:n]]


def explain(exc: Exception) -> str:
    """Message lisible pour l'interface ; le détail technique reste à la fin."""
    text = str(exc)
    model = text.split(" : ")[0] if " : " in text else None
    if model and (
        "DEGRADED" in text
        or any(f"HTTP {c}" in text for c in (429, 500, 502, 503, 504))
    ):
        return (
            f"The NVIDIA model service is unavailable or overloaded right now ({model}). "
            "This is outside finrag: try again in a few minutes."
        )
    if model and "HTTP 404" in text:
        return (
            f"The NVIDIA model {model} cannot be reached from this account right now "
            "(“Not Found”). This is outside finrag: the model may be redeployed or withdrawn."
        )
    return f"{type(exc).__name__}: {text}"


def steps(
    question: str, mode: str, engine: Engine, history: list[dict] | None = None
) -> Iterator[str]:
    start = time.perf_counter()

    def elapsed() -> float:
        return round(time.perf_counter() - start, 1)

    try:
        # Une question de suivi (« Et en 2021 ? ») est d'abord réécrite en question autonome.
        if history:
            rewritten = engine.standalone(question, history)
            if rewritten != question:
                question = rewritten
                yield event("rewrite", {"question": question})
        # Le type de message et l'analyse de la question sont demandés en même temps.
        with ThreadPoolExecutor(2) as pool:
            intent = pool.submit(engine.intent, question)
            plan = engine.plan(question)
            intent = intent.result()
        yield event(
            "plan",
            {
                "companies": list(plan.companies),
                "named_company": plan.named_company,
                "year": plan.year,
                "quarter": plan.quarter,
            },
        )
        early = early_reply(intent, plan, engine.companies)
        early = early or engine.missing_period(question, plan)
        if early:
            result = result_view(early, engine.catalog)
            filings = (
                period_choices(plan, engine.catalog)
                if early.get("missing") == "period"
                else []
            )
            yield event("result", result | {"seconds": elapsed(), "filings": filings})
            return
        pages, warnings = engine.search(question)
        views = [page_view(p, engine.catalog) for p in pages]
        yield event(
            "pages", {"pages": views, "seconds": elapsed(), "warnings": warnings}
        )
        raw = engine.answer(question, pages, thinking=mode == "thorough")
        result = result_view(raw, engine.catalog)
        filings = (
            latest_filings(plan, engine.catalog) if result["status"] != "answer" else []
        )
        # Une réponse déjà calculée revient du cache : on garde aussi la durée d'origine.
        extra = {"seconds": elapsed(), "model_seconds": raw.get("seconds")}
        yield event("result", result | extra | {"filings": filings})
    except Exception as exc:  # noqa: BLE001 - l'interface doit toujours recevoir une fin
        yield event("error", {"message": explain(exc), "detail": str(exc)[:500]})


limiter = from_env()


@app.post("/api/ask")
def ask(body: Ask, request: Request, engine: EngineDep) -> StreamingResponse:
    if reason := limiter.refusal(visitor(request)):
        raise HTTPException(status_code=429, detail=reason)
    return StreamingResponse(
        steps(
            body.question.strip(),
            body.mode,
            engine,
            [e.model_dump() for e in body.history],
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/pdf/{doc}")
def pdf(doc: str, engine: EngineDep) -> FileResponse:
    # Seuls les noms du catalogue sont acceptés : pas de chemin construit par l'utilisateur.
    if doc not in engine.catalog:
        raise HTTPException(404, "Unknown document")
    return FileResponse(BENCH / "pdfs" / f"{doc}.pdf", media_type="application/pdf")


@app.get("/api/companies")
def companies(engine: EngineDep) -> list[dict]:
    by_company: dict[str, list[Report]] = {}
    for report in engine.catalog.values():
        by_company.setdefault(report.company, []).append(report)
    return [
        {
            "name": name,
            "filings": len(reports),
            "first": min(min(r.years) for r in reports),
            "last": max(max(r.years) for r in reports),
        }
        for name, reports in sorted(by_company.items())
    ]


def report(name: str) -> dict:
    with (RESULTS / name / "report.json").open(encoding="utf-8") as f:
        return json.load(f)


def published(name: str) -> dict | None:
    """Notes humaines publiées par FinanceBench pour un autre système, si présentes."""
    path = BENCH / "results" / f"{name}.jsonl"
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as f:
        labels = Counter(json.loads(line)["label"] for line in f)
    return {
        "n": sum(labels.values()),
        "correct": labels["Correct Answer"],
        "incorrect": labels["Incorrect Answer"],
        "abstain": labels["Refusal"],
        "clarify": 0,
    }


@cache
def results_summary() -> dict:
    """Tous les chiffres viennent des exécutions enregistrées dans `results/`."""
    thorough = report("step3-reliable-shared")
    systems = [
        {"name": "finrag, thorough", **thorough["answers"]["all"]},
        {"name": "finrag, fast", **report("step3-fast-shared")["answers"]["all"]},
    ]
    if gpt := published("gpt-4-1106-preview_sharedStore"):
        systems.append({"name": "GPT-4 Turbo (FinanceBench, 2023)", **gpt})
    ablation = [
        ("Keywords only", "baseline-shared"),
        ("+ company and period", "step2-targeted-shared"),
        ("+ semantic search", "step2-hybrid-shared"),
        ("+ reranking", "step2-rerank-shared"),
    ]
    questions = {q["id"]: q for q in load_questions()}
    mistakes = []
    with (RESULTS / "step3-reliable-shared" / "answers.jsonl").open(
        encoding="utf-8"
    ) as f:
        for line in f:
            row = json.loads(line)
            if row["outcome"] == "incorrect":
                q = questions[row["id"]]
                mistakes.append(
                    {
                        "question": q["question"],
                        "company": q["company"],
                        "answer": row["answer"],
                        "expected": q["gold"],
                    }
                )
    with (RESULTS / "judge_check.json").open(encoding="utf-8") as f:
        judge = json.load(f)
    return {
        "date": thorough["date"],
        "model": thorough["answer_model"],
        "judge_model": thorough["judge_model"],
        "judge_agreement": judge["agreement"],
        "judge_sample": judge["n"],
        "systems": systems,
        "ablation": [
            {"name": name, "correct": report(run)["answers"]["all"]["correct"]}
            for name, run in ablation
        ],
        "test_split": thorough["answers"]["by_split"]["test"],
        "traps": report("step3-reliable-traps")["answers"]["all"],
        "mistakes": mistakes,
        "live": live_run(thorough["answer_model"]),
    }


# Mesure complète du modèle qui répond aujourd'hui, quand ce n'est plus celui de la v1.0.
LIVE_RUNS = {"nvidia/nemotron-3.5-super-vl-120b-a12b": "step6-super-shared"}


def live_run(measured_model: str) -> dict | None:
    if ANSWER_MODEL == measured_model or ANSWER_MODEL not in LIVE_RUNS:
        return None
    run = report(LIVE_RUNS[ANSWER_MODEL])
    return {"model": ANSWER_MODEL, **run["answers"]["all"]}


@app.get("/api/results")
def results() -> dict:
    return results_summary()


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "loaded": _engine is not None}
