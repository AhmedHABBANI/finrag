"""Chargement de FinanceBench. À n'utiliser que pour l'évaluation."""

import hashlib
import json

from finrag.config import BENCH, FOLLOWUPS, INTENTS, PERIODS, TRAPS


def split_of(company: str) -> str:
    """Un tiers des entreprises sert aux réglages (dev), le reste au score final (test)."""
    return (
        "dev"
        if int(hashlib.sha256(company.encode()).hexdigest(), 16) % 3 == 0
        else "test"
    )


def load_questions() -> list[dict]:
    path = BENCH / "financebench_open_source.jsonl"
    with path.open(encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    return [
        {
            "id": r["financebench_id"],
            "company": r["company"],
            "split": split_of(r["company"]),
            "type": r["question_type"],
            "question": r["question"],
            "gold": r["answer"],
            # FinanceBench numérote les pages à partir de 0.
            "evidence": sorted(
                {(e["doc_name"], e["evidence_page_num"] + 1) for e in r["evidence"]}
            ),
        }
        for r in rows
    ]


def load_traps() -> list[dict]:
    """Questions écrites pour ce projet, dont la réponse est absente des documents."""
    with TRAPS.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def load_followups() -> list[dict]:
    """Conversations écrites pour ce projet, avec ce que la question réécrite doit contenir
    (eval/followups.jsonl)."""
    with FOLLOWUPS.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def load_periods() -> list[dict]:
    """Questions sans période écrites pour ce projet, avec la décision attendue
    (eval/periods.jsonl) : demander la période, ou prendre le dernier rapport."""
    with PERIODS.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def load_intents() -> list[dict]:
    """Messages écrits pour ce projet, avec l'intention attendue (eval/intents.jsonl)."""
    with INTENTS.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]
