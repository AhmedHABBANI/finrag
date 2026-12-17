"""Vecteurs de sens des pages et des questions (API d'embeddings NVIDIA)."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from finrag.catalog import build_catalog
from finrag.config import EMBED_DIM, EMBED_MODEL, PAGES, QUERY_CACHE, VECTORS
from finrag.llm import post

BATCH = 48


def embed(texts: list[str], input_type: str) -> np.ndarray:
    """`input_type` vaut « passage » ou « query ». Les vecteurs sont normalisés."""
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
    """Comme `embed`, avec cache disque : une évaluation relancée donne le même classement."""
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
