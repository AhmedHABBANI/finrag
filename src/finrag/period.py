"""Demande la période quand la question n'en donne aucune et que la réponse en dépend.

« What was AMD's revenue? » dépend de l'année : finrag demande laquelle. « What industry is
Amcor in? » ne dépend d'aucune : le rapport le plus récent convient, comme avant.
Le modèle rapide n'est consulté que si la question nomme une entreprise sans période ; l'analyse
de la question et la recherche restent celles qui ont été mesurées.
"""

import re

from finrag.config import PLAN_MODEL
from finrag.llm import chat
from finrag.plan import Plan

ASK = "ask"
LATEST = "latest"

SYSTEM = """You check questions about the filings (10-K, 10-Q, 8-K, earnings releases) of a \
US listed company. The question names no fiscal year, quarter or date. Decide whether finrag \
must ask which period the user means before answering.
ask: the answer changes from one fiscal year or quarter to another, and nothing points to the \
most recent one: an amount, a ratio, a count, a growth rate, a one-off event (a vote, a deal, \
a charge, a change of management), or "this report" or "the filing" without saying which. \
Examples: "What was the company's operating income?", "How many stores did it close?", "What \
did shareholders vote on at the annual meeting?"
latest: the most recent filing answers it: what the company does, its industry, products, \
customers, competitors, locations, strategy or risks in general, whether its business is \
seasonal or cyclical; a trend over the years ("historically", \
"stable trend", "over time"); or wording that points to now ("current", "latest", "most \
recent", "today", "still"). Examples: "What does the company make?", "Who are its customers?", \
"Has its dividend grown steadily?", "Who is the current CFO?"
Reply with the label only: ask or latest."""


def parse_period(content: str) -> str:
    """Le premier libellé connu ; dans le doute, on garde le comportement d'avant."""
    text = content.lower()
    found = [
        (m.start(), name)
        for name in (ASK, LATEST)
        if (m := re.search(rf"\b{name}\b", text))
    ]
    return min(found)[1] if found else LATEST


def period_need(question: str) -> str:
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Question:\n<<<{question}>>>\nLabel:"},
    ]
    return parse_period(
        chat(PLAN_MODEL, messages, max_tokens=100, thinking=False)["content"]
    )


# Une tendance ou le présent : le dernier rapport convient. Le modèle demandait quand même
# la période pour « stable over the years » ou « still paying a dividend ».
TREND_OR_NOW = re.compile(
    r"\b(historic\w*|over (the|recent) years|over time|trends?|trended|consistent\w*|stable|"
    r"steady|steadily|still|current\w*|latest|most recent|today|now)\b",
    re.IGNORECASE,
)


def asks_for_period(question: str, plan: Plan) -> bool:
    """Seulement pour une entreprise couverte et sans période écrite."""
    if not plan.companies or plan.year is not None or plan.quarter is not None:
        return False
    if TREND_OR_NOW.search(question):
        return False
    return period_need(question) == ASK


def period_reply(plan: Plan) -> dict:
    company = " or ".join(plan.companies)
    return {
        "answer": (
            f"Which period do you mean? The answer depends on the filing, and {company}'s "
            "filings cover several years. Name a fiscal year or a quarter, or pick a filing."
        ),
        "abstain": False,
        "clarify": True,
        "missing": "period",
    }


def missing_period(question: str, plan: Plan) -> dict | None:
    return period_reply(plan) if asks_for_period(question, plan) else None
