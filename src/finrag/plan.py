"""Comprend la question : entreprise, période, type de rapport et requêtes de recherche."""

import re
from dataclasses import dataclass, field, replace

from finrag.catalog import Report
from finrag.config import PLAN_MODEL
from finrag.llm import chat, parse_json

SYSTEM = """You prepare a search over company filings. Read the question and fill this JSON object:
{{"companies": [names copied from the list below; empty if none applies],
 "named_company": string or null,
 "fiscal_year": most recent fiscal year the question is about, or null,
 "quarter": 1 to 4 if the question is about a quarter, otherwise null,
 "kinds": filings most likely to hold the answer, from "10K", "10Q", "8K", "EARNINGS",
 "queries": [1 to 4 short keyword queries]}}
Each query targets one page that holds needed data, in the wording used by filings, for example \
"consolidated balance sheets accounts payable inventories" or "consolidated statements of cash \
flows purchases of property plant and equipment". For a ratio, write one query per financial \
statement needed. Leave company names and instructions about answer format out of the queries. \
Examples of queries: for days payable outstanding, "consolidated balance sheets accounts payable \
inventories" and "consolidated statements of income cost of sales"; for capex as a share of \
revenue, "consolidated statements of cash flows purchases of property plant and equipment" and \
"consolidated statements of income net sales"; for a dividend payout ratio, "consolidated \
statements of cash flows dividends paid" and "consolidated statements of income net income".
Set "named_company" to the company name written in the question, even if it is not in the list \
below, or null if the question names no company.
Do not answer the question. Reply with the JSON object only.

Companies: {companies}"""


@dataclass(frozen=True)
class Plan:
    companies: tuple[str, ...] = ()
    named_company: str | None = None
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
        named_company=named
        if isinstance(named := data.get("named_company"), str)
        else None,
        year=_int(data.get("fiscal_year")),
        quarter=_int(data.get("quarter")),
        kinds=tuple(strings("kinds")),
        queries=tuple(strings("queries")[:4]),
    )


def _norm(text: str) -> str:
    return f" {' '.join(re.findall(r'[a-z0-9]+', text.lower().replace(chr(39) + 's', '')))} "


def named_companies(question: str, companies: list[str]) -> list[str]:
    """Entreprises nommées dans la question : nom complet, ou sigle comme MGM, CVS ou 3M."""
    found = []
    for company in companies:
        acronym = re.match(r"[A-Z0-9]{2,}(?= )", company)
        if _norm(company) in _norm(question) or (
            acronym and re.search(rf"\b{acronym.group()}\b", question)
        ):
            found.append(company)
    return found


def match_company(name: str | None, companies: list[str]) -> list[str]:
    """Rapproche un nom court (« JPM », « Boeing Co ») du catalogue, s'il est sans ambiguïté."""
    short = _norm(name or "").strip()
    if len(short) < 2:
        return []
    matches = [
        c
        for c in companies
        if _norm(c).strip().startswith(short) or _norm(short).startswith(_norm(c))
    ]
    return matches if len(matches) == 1 else []


def latest_year(question: str) -> int | None:
    """Dernière année citée : 2022, FY2022, FY22 ou Q2'2023. None si la question n'en cite pas."""
    # « Q22023 » s'écrit parfois sans espace : le trimestre colle à l'année.
    years = [
        int(y)
        for y in re.findall(r"(?:(?<!\d)|(?<=Q[1-4]))(20[0-4]\d)(?!\d)", question)
    ]
    years += [2000 + int(y) for y in re.findall(r"FY\s?'?(\d{2})(?!\d)", question)]
    return max(years, default=None)


def make_plan(question: str, companies: list[str]) -> Plan:
    messages = [
        {"role": "system", "content": SYSTEM.format(companies="; ".join(companies))},
        {"role": "user", "content": question},
    ]
    content = chat(PLAN_MODEL, messages, max_tokens=1000, thinking=False)["content"]
    plan = parse_plan(content, companies)
    # Noms, années et trimestres écrits dans la question sont lus par du code : plus fiable.
    found = dict.fromkeys(
        [
            *plan.companies,
            *named_companies(question, companies),
            *match_company(plan.named_company, companies),
        ]
    )
    return replace(
        plan,
        companies=tuple(found),
        year=latest_year(question),
        quarter=plan.quarter
        if re.search(r"Q[1-4]|quarter", question, re.IGNORECASE)
        else None,
    )
