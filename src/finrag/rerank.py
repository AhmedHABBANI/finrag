"""Reclasse les pages candidates avec un modèle de langue."""

import json
import re

from finrag.config import RERANK_MODEL
from finrag.llm import chat, parse_json

MAX_CHARS = 3500
SYSTEM = "You rank pages of company filings. You never answer the question itself."
# Placée après les pages : sans raisonnement, le modèle oublie une consigne trop éloignée.
TASK = """Task: list the ids of the pages that contain the data needed to answer the question below.
Prefer primary financial statements of the right company and period over summaries or mentions.
If several pages are needed (for example income statement and balance sheet), include each one.
Do not answer the question. Reply only with {"ids": [page ids, most useful first, at most 10]}"""


def parse_ids(content: str, count: int) -> list[int]:
    """Lit les numéros de page, que le modèle écrit 8, "8" ou ["8"] selon les cas."""
    ids = re.findall(r"\d+", json.dumps((parse_json(content) or {}).get("ids")))
    return [i for i in dict.fromkeys(map(int, ids)) if 1 <= i <= count]


def rerank(question: str, pages: list[dict], headers: dict[str, str]) -> list[dict]:
    """Place les pages choisies en tête ; les autres gardent leur ordre."""
    listing = "\n\n".join(
        f'<page id="{i}" source="{headers[p["doc"]]}">\n{p["text"][:MAX_CHARS]}\n</page>'
        for i, p in enumerate(pages, 1)
    )
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"{listing}\n\n{TASK}\nQuestion: {question}"},
    ]
    chosen = parse_ids(
        chat(RERANK_MODEL, messages, max_tokens=300, thinking=False)["content"],
        len(pages),
    )
    return [pages[i - 1] for i in chosen] + [
        p for i, p in enumerate(pages, 1) if i not in chosen
    ]
