"""Recherche par mots-clés (BM25) sur les pages."""

import json
import re
from pathlib import Path

import bm25s
import numpy as np

from finrag.config import INDEX, PAGES

STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "if",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "their",
        "this",
        "to",
        "was",
        "were",
        "what",
        "which",
        "who",
        "will",
        "with",
        "does",
        "did",
        "do",
        "how",
        "we",
        "you",
        "your",
        "our",
        "us",
    ]
)


def tokenize(text: str) -> list[str]:
    # Les séparateurs de milliers sont retirés pour que « 1,577 » et « 1577 » se correspondent.
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text.lower())
    return [t for t in re.findall(r"[^\W_]+", text) if t not in STOPWORDS]


class BM25Index:
    def __init__(self, pages: list[dict], bm25: bm25s.BM25):
        self.pages = pages
        self.bm25 = bm25
        self.docs = np.array([p["doc"] for p in pages])

    @classmethod
    def build(cls, pages: list[dict]) -> "BM25Index":
        bm25 = bm25s.BM25()
        bm25.index([tokenize(p["text"]) for p in pages], show_progress=False)
        return cls(pages, bm25)

    @classmethod
    def load(cls, index: Path = INDEX, pages: Path = PAGES) -> "BM25Index":
        with pages.open(encoding="utf-8") as f:
            return cls([json.loads(line) for line in f], bm25s.BM25.load(index))

    def scores(self, query: str) -> np.ndarray:
        """Score BM25 de chaque page."""
        tokens = [
            t for t in dict.fromkeys(tokenize(query)) if t in self.bm25.vocab_dict
        ]
        return self.bm25.get_scores(tokens) if tokens else np.zeros(len(self.pages))

    def search(self, query: str, k: int, docs: set[str] | None = None) -> list[dict]:
        """Renvoie les k meilleures pages ; `docs` restreint la recherche à ces documents."""
        scores = self.scores(query)
        if docs is not None:
            scores = np.where(np.isin(self.docs, list(docs)), scores, 0)
        best = np.argsort(-scores, kind="stable")[:k]
        return [
            {**self.pages[i], "score": float(scores[i])} for i in best if scores[i] > 0
        ]


def main() -> None:
    with PAGES.open(encoding="utf-8") as f:
        index = BM25Index.build([json.loads(line) for line in f])
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    index.bm25.save(INDEX)
    print(f"{len(index.pages)} pages indexées -> {INDEX}")


if __name__ == "__main__":
    main()
