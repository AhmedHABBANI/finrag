"""Catalogue des rapports : entreprise, type et période, déduits du nom de fichier."""

import json
import re
from dataclasses import dataclass

from finrag.config import BENCH

TYPES = {
    "10K": "10-K annual report",
    "ANNUALREPORT": "annual report",
    "10Q": "10-Q quarterly report",
    "8K": "8-K current report",
    "EARNINGS": "earnings release",
}
# Entreprises présentes dans les PDF mais absentes des métadonnées de FinanceBench.
EXTRA_COMPANIES = {"BOSTONPROPERTIES": "Boston Properties"}


@dataclass(frozen=True)
class Report:
    doc: str
    company: str
    kind: str  # clé de TYPES
    years: frozenset[
        int
    ]  # exercice du nom de fichier et année de la date, si elle existe
    quarter: int | None
    date: str | None

    @property
    def header(self) -> str:
        period = " ".join(str(y) for y in sorted(self.years))
        if self.quarter:
            period += f" Q{self.quarter}"
        date = f", dated {self.date}" if self.date else ""
        return f"{self.company}, {TYPES[self.kind]}, fiscal {period}{date}"


def prefix_of(doc: str) -> str:
    return re.split(r"_(?=\d{4}(?:Q\d)?_|8K_)", doc)[0].upper()


def parse(doc: str, companies: dict[str, str]) -> Report:
    prefix = prefix_of(doc)
    rest = doc[len(prefix) :].upper()
    date = re.search(r"\d{4}-\d{2}-\d{2}", rest)
    years = {int(y) for y in re.findall(r"_(\d{4})(?=Q\d|_)", rest)}
    if date:
        years.add(int(date.group()[:4]))
    quarter = re.search(r"\d{4}Q(\d)", rest)
    kind = next(k for k in TYPES if k in rest)
    return Report(
        doc=doc,
        company=companies[prefix],
        kind=kind,
        years=frozenset(years),
        quarter=int(quarter.group(1)) if quarter else None,
        date=date.group() if date else None,
    )


def load_companies() -> dict[str, str]:
    path = BENCH / "financebench_document_information.jsonl"
    with path.open(encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    return {prefix_of(r["doc_name"]): r["company"] for r in rows} | EXTRA_COMPANIES


def build_catalog(docs: list[str]) -> dict[str, Report]:
    companies = load_companies()
    return {doc: parse(doc, companies) for doc in docs}
