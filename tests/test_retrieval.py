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
