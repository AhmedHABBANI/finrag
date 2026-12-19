"""Chaîne de recherche. Chaque variante ajoute un composant à la précédente.

- bm25     : mots-clés sur la question brute (référence de l'étape 1)
- targeted : + compréhension de la question (entreprise, période, requêtes courtes)
- hybrid   : + recherche par le sens
- rerank   : + reclassement des 40 premières pages par un modèle
"""

from dataclasses import replace

import numpy as np

from finrag.catalog import build_catalog
from finrag.config import VECTORS
from finrag.embed import embed_queries
from finrag.plan import Plan, make_plan
from finrag.rerank import rerank
from finrag.retrieval import BM25Index

VARIANTS = ("bm25", "targeted", "hybrid", "rerank")
DEPTH = 100  # pages gardées par liste avant fusion
RRF_K = 60
RERANK_POOL = 40


class Searcher:
    def __init__(self, variant: str, fallback: bool = False):
        """`fallback` : si la recherche par le sens échoue, continuer avec les mots-clés.

        L'évaluation la laisse désactivée, pour ne jamais mesurer un mélange des deux modes.
        """
        if variant not in VARIANTS:
            raise ValueError(variant)
        self.level = VARIANTS.index(variant)
        self.index = BM25Index.load()
        self.catalog = build_catalog(sorted(set(self.index.docs)))
        self.companies = sorted({r.company for r in self.catalog.values()})
        self.fallback = fallback
        self.rerank_failures: dict[str, str] = {}
        self.semantic_failures: dict[str, str] = {}
        self.vectors = np.load(VECTORS) if self.level >= 2 else None

    def search(self, question: str, k: int, docs: set[str] | None = None) -> list[dict]:
        """Renvoie les k meilleures pages ; `docs` restreint la recherche à ces documents."""
        if self.level == 0:
            return self.index.search(question, k, docs)
        plan = make_plan(question, self.companies)
        if docs is None and plan.companies:
            docs = {d for d, r in self.catalog.items() if r.company in plan.companies}
        if plan.year is None and plan.companies:
            # Sans période dans la question, le rapport le plus récent est le plus utile.
            plan = replace(plan, year=max(max(self.catalog[d].years) for d in docs))
        pages = self._fuse(question, plan, docs)
        if self.level >= 3:
            headers = {d: r.header for d, r in self.catalog.items()}
            try:
                head = rerank(question, pages[:RERANK_POOL], headers)
                pages = head + pages[RERANK_POOL:]
            except RuntimeError as exc:
                # Le classement fusionné reste utilisable : mieux vaut répondre que planter.
                self.rerank_failures[question] = str(exc)
        return [{**p, "header": self.catalog[p["doc"]].header} for p in pages[:k]]

    def _fuse(self, question: str, plan: Plan, docs: set[str] | None) -> list[dict]:
        queries = list(dict.fromkeys([question, *plan.queries]))
        mask = np.ones(len(self.index.docs), bool)
        if docs is not None:
            mask = np.isin(self.index.docs, list(docs))
        score_lists = [self.index.scores(q) for q in queries]
        if self.vectors is not None:
            try:
                score_lists += list(embed_queries(queries) @ self.vectors.T)
            except RuntimeError as exc:
                if not self.fallback:
                    raise
                self.semantic_failures[question] = str(exc)

        weights = {d: plan.weight(r) for d, r in self.catalog.items()}
        fused: dict[int, float] = {}
        for scores in score_lists:
            scores = np.where(mask, scores, -np.inf)
            for rank, i in enumerate(np.argsort(-scores, kind="stable")[:DEPTH], 1):
                if np.isfinite(scores[i]):
                    fused[i] = fused.get(i, 0) + 1 / (RRF_K + rank)
        fused = {i: s * weights[self.index.docs[i]] for i, s in fused.items()}
        order = sorted(fused, key=lambda i: -fused[i])
        return [{**self.index.pages[i], "score": fused[i]} for i in order]
