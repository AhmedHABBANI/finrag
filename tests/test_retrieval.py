from finrag.retrieval import BM25Index, tokenize

PAGES = [
    {"doc": "A", "page": 1, "text": "Capital expenditures were 1,577 million"},
    {"doc": "A", "page": 2, "text": "Employees and culture"},
    {
        "doc": "B",
        "page": 1,
        "text": "Capital expenditures and other capital expenditures",
    },
]


def test_tokenize_joins_thousands_and_drops_stopwords():
    assert tokenize("The PP&E was $1,577.5") == ["pp", "e", "1577", "5"]


def test_search_ranks_and_filters_by_document():
    index = BM25Index.build(PAGES)
    assert index.search("1577", 5)[0]["page"] == 1
    assert {p["doc"] for p in index.search("capital expenditures", 5)} == {"A", "B"}
    assert {p["doc"] for p in index.search("capital expenditures", 5, {"B"})} == {"B"}


def test_search_without_known_word_returns_nothing():
    assert BM25Index.build(PAGES).search("zzz", 5) == []


def test_semantic_failure_falls_back_only_when_allowed(monkeypatch):
    import numpy as np
    import pytest

    from finrag import search as search_module
    from finrag.catalog import Report
    from finrag.plan import Plan

    def broken(queries):
        raise RuntimeError("embed : HTTP 400 DEGRADED")

    class Index:
        def __init__(self):
            self.docs = np.array(["A_2022_10K", "A_2022_10K"])
            self.pages = [{"doc": "A_2022_10K", "page": n} for n in (1, 2)]

        def scores(self, query):
            return np.array([0.0, 1.0])

    monkeypatch.setattr(search_module, "embed_queries", broken)
    searcher = search_module.Searcher.__new__(search_module.Searcher)
    report = Report("A_2022_10K", "A", "10K", frozenset({2022}), None, None)
    searcher.index, searcher.catalog = Index(), {"A_2022_10K": report}
    searcher.vectors = np.zeros((2, 4), np.float32)
    searcher.semantic_failures = {}

    searcher.fallback = False
    with pytest.raises(RuntimeError):
        searcher._fuse("q", Plan(), None)

    searcher.fallback = True
    pages = searcher._fuse("q", Plan(), None)
    assert [p["page"] for p in pages] == [2, 1]
    assert "DEGRADED" in searcher.semantic_failures["q"]
