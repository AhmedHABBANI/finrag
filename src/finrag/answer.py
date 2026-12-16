"""Produit une réponse citée à partir des pages retrouvées."""

from finrag.config import ANSWER_MODEL
from finrag.llm import chat, parse_json

SYSTEM = """You answer questions about company filings using only the provided pages.
If the pages do not contain the information needed, abstain instead of guessing.
Reply with one JSON object and nothing else:
{"abstain": true or false, "answer": "concise answer with units and fiscal period, or the missing \
information", "citations": [{"doc": "document name", "page": page number}]}
Cite only pages you actually used."""


def build_messages(question: str, pages: list[dict]) -> list[dict]:
    context = "\n\n".join(
        f'<page doc="{p["doc"]}" page="{p["page"]}">\n{p["text"]}\n</page>'
        for p in pages
    )
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"{context}\n\nQuestion: {question}"},
    ]


def parse_answer(content: str) -> dict:
    data = parse_json(content)
    if data is None or "answer" not in data:
        return {
            "answer": content,
            "abstain": False,
            "citations": [],
            "parse_error": True,
        }
    citations = []
    for c in data.get("citations") or []:
        try:
            citations.append((str(c["doc"]), int(c["page"])))
        except (KeyError, TypeError, ValueError):
            continue
    return {
        "answer": str(data["answer"]),
        "abstain": data.get("abstain") is True,
        "citations": list(dict.fromkeys(citations)),
        "parse_error": False,
    }


def answer(question: str, pages: list[dict], model: str = ANSWER_MODEL) -> dict:
    result = chat(model, build_messages(question, pages))
    return {
        **parse_answer(result["content"]),
        "seconds": result["seconds"],
        "tokens": result["usage"].get("total_tokens", 0),
    }
