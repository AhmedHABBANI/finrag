"""Vecteurs de sens des pages et des questions.

Par défaut, calculés sur la machine avec les poids publiés par NVIDIA (le service gratuit de
l'API a cessé fin 2026). L'API reste utilisable avec FINRAG_EMBED=api.
"""

import hashlib
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from finrag.catalog import build_catalog
from finrag.config import (
    EMBED_BACKEND,
    EMBED_DIM,
    EMBED_LOCAL,
    EMBED_MODEL,
    MODELS,
    PAGES,
    QUERY_CACHE,
    VECTORS,
)
from finrag.llm import post

BATCH = 48


_lock = threading.Lock()
_model = None


def shorten(vectors: np.ndarray) -> np.ndarray:
    """Garde les EMBED_DIM premières dimensions et renormalise, comme le fait l'API."""
    vectors = np.asarray(vectors, dtype=np.float32)[:, :EMBED_DIM]
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def local_model():
    """Charge le modèle une fois (environ 7 s ; 3 Go téléchargés dans data/models au premier usage)."""
    global _model
    if _model is None:
        os.environ.setdefault("HF_HOME", str(MODELS))
        import torch
        from sentence_transformers import SentenceTransformer

        # En float32, le processeur calcule trois fois plus vite qu'en bfloat16, pour les mêmes vecteurs.
        _model = SentenceTransformer(
            EMBED_LOCAL, device="cpu", model_kwargs={"dtype": torch.float32}
        )
    return _model


def embed_local(texts: list[str], input_type: str) -> np.ndarray:
    # Un calcul à la fois : en parallèle, les questions se disputeraient les mêmes cœurs.
    with _lock:
        model = local_model()
        encode = model.encode_query if input_type == "query" else model.encode_document
        return shorten(encode(texts, convert_to_numpy=True))


def embed(texts: list[str], input_type: str) -> np.ndarray:
    """`input_type` vaut « passage » ou « query ». Les vecteurs sont normalisés."""
    if EMBED_BACKEND == "local":
        return embed_local(texts, input_type)
    data = post(
        "embeddings",
        {
            "model": EMBED_MODEL,
            "input": texts,
            "input_type": input_type,
            "dimensions": EMBED_DIM,
            "encoding_format": "float",
        },
    )["data"]
    vectors = np.array(
        [d["embedding"] for d in sorted(data, key=lambda d: d["index"])],
        dtype=np.float32,
    )
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def embed_queries(queries: list[str]) -> np.ndarray:
    """Comme `embed`, avec cache disque : une évaluation relancée donne le même classement.

    La clé ne dépend pas du lieu de calcul : modèle local et API donnent les mêmes vecteurs.
    """
    key = json.dumps([EMBED_MODEL, EMBED_DIM, queries]).encode()
    cached = QUERY_CACHE / f"{hashlib.sha256(key).hexdigest()}.npy"
    if not cached.exists():
        QUERY_CACHE.mkdir(parents=True, exist_ok=True)
        np.save(cached, embed(queries, "query"))
    return np.load(cached)


def main() -> None:
    with PAGES.open(encoding="utf-8") as f:
        pages = [json.loads(line) for line in f]
    catalog = build_catalog(sorted({p["doc"] for p in pages}))
    texts = [f"{catalog[p['doc']].header}\n{p['text']}" for p in pages]

    # Un fichier par lot : une interruption ne fait pas tout recommencer.
    parts = VECTORS.parent / f"vectors-{EMBED_DIM}"
    parts.mkdir(parents=True, exist_ok=True)

    def run(start: int) -> np.ndarray:
        path = parts / f"{start:06d}.npy"
        if not path.exists():
            np.save(path, embed(texts[start : start + BATCH], "passage"))
        return np.load(path)

    chunks = []
    starts = range(0, len(texts), BATCH)
    with ThreadPoolExecutor(4) as pool:
        for i, chunk in enumerate(pool.map(run, starts), 1):
            chunks.append(chunk)
            if i % 100 == 0:
                print(f"{i}/{len(starts)} lots", flush=True)
    vectors = np.concatenate(chunks)
    assert len(vectors) == len(pages)
    np.save(VECTORS, vectors)
    print(f"{vectors.shape} -> {VECTORS}")


if __name__ == "__main__":
    main()
