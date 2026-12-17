"""Comprend la question : entreprise, période, type de rapport et requêtes de recherche."""

import re
from dataclasses import dataclass, field, replace

from finrag.catalog import Report
from finrag.config import PLAN_MODEL
from finrag.llm import chat, parse_json

SYSTEM = """You prepare a search over company filings. Read the question and fill this JSON object:
{{"companies": [names copied from the list below; empty if none applies],
 "fiscal_year": most recent fiscal year the question is about, or null,
 "quarter": 1 to 4 if the question is about a quarter, otherwise null,
 "kinds": filings most likely to hold the answer, from "10K", "10Q", "8K", "EARNINGS",
 "queries": [1 to 4 short keyword queries]}}
Each query targets one page that holds needed data, in the wording used by filings, for example \
"consolidated balance sheets accounts payable inventories" or "consolidated statements of cash \
flows purchases of property plant and equipment". For a ratio, write one query per financial \
statement needed. Leave company names and instructions about answer format out of the queries. \
Do not answer the question. Reply with the JSON object only.

Companies: {companies}"""


@dataclass(frozen=True)
class Plan:
    companies: tuple[str, ...] = ()
    year: int | None = None
    quarter: int | None = None
    kinds: tuple[str, ...] = ()
    queries: tuple[str, ...] = field(default=())

    def weight(self, report: Report) -> float:
        """Favorise les rapports de la bonne période et du bon type, sans exclure les autres."""
        weight = 1.0
        if self.year in report.years:
            weight += 1.0
            if self.quarter and self.quarter == report.quarter:
                weight += 0.5
        kind = "10K" if report.kind == "ANNUALREPORT" else report.kind
        if kind in self.kinds:
            weight += 0.5
        return weight


def _int(value: object) -> int | None:
    try:
        return int(value)  # type: ignore[call-overload]
    except (TypeError, ValueError):
        return None


def parse_plan(content: str, companies: list[str]) -> Plan:
    data = parse_json(content) or {}

    def strings(key: str) -> list[str]:
        value = data.get(key)
        return (
            [v for v in value if isinstance(v, str)] if isinstance(value, list) else []
        )

    return Plan(
        companies=tuple(c for c in strings("companies") if c in companies),
        year=_int(data.get("fiscal_year")),
        quarter=_int(data.get("quarter")),
        kinds=tuple(strings("kinds")),
        queries=tuple(strings("queries")[:4]),
    )


def named_companies(question: str, companies: list[str]) -> list[str]:
    """Entreprises dont le nom figure tel quel dans la question, casse et ponctuation ignorées."""

    def norm(text: str) -> str:
        return f" {' '.join(re.findall(r'[a-z0-9]+', text.lower()))} "

    return [c for c in companies if norm(c) in norm(question.replace("'s", ""))]


def make_plan(question: str, companies: list[str]) -> Plan:
    messages = [
        {"role": "system", "content": SYSTEM.format(companies="; ".join(companies))},
        {"role": "user", "content": question},
    ]
    plan = parse_plan(chat(PLAN_MODEL, messages)["content"], companies)
    # Le modèle oublie parfois une entreprise pourtant nommée.
    found = dict.fromkeys([*plan.companies, *named_companies(question, companies)])
    return replace(plan, companies=tuple(found))
