import numpy as np

from finrag import embed
from finrag.config import EMBED_DIM


def test_shorten_keeps_the_first_dimensions_and_renormalizes():
    full = np.zeros((2, 2048), dtype=np.float32)
    full[0, 0], full[0, EMBED_DIM] = 3.0, 4.0  # la partie coupée ne doit pas compter
    full[1, :2] = [1.0, 1.0]
    short = embed.shorten(full)
    assert short.shape == (2, EMBED_DIM)
    assert np.allclose(np.linalg.norm(short, axis=1), 1.0)
    assert np.isclose(short[0, 0], 1.0)


def test_local_backend_uses_the_query_or_document_prefix(monkeypatch):
    calls = []

    class FakeModel:
        def encode_query(self, texts, convert_to_numpy):
            calls.append(("query", texts))
            return np.ones((len(texts), 2048))

        def encode_document(self, texts, convert_to_numpy):
            calls.append(("document", texts))
            return np.ones((len(texts), 2048))

    monkeypatch.setattr(embed, "local_model", FakeModel)
    assert embed.embed_local(["q"], "query").shape == (1, EMBED_DIM)
    embed.embed_local(["p1", "p2"], "passage")
    assert calls == [("query", ["q"]), ("document", ["p1", "p2"])]
