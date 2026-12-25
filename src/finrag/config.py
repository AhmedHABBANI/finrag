"""Chemins, modèles et réglages communs."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
BENCH = DATA / "financebench"
PAGES = DATA / "processed" / "pages.jsonl"
INDEX = DATA / "index" / "bm25"
VECTORS = DATA / "index" / "vectors.npy"
QUERY_CACHE = Path(os.environ.get("FINRAG_QUERY_CACHE", DATA / "cache" / "queries"))
LLM_CACHE = DATA / "cache" / "llm"
TRAPS = ROOT / "eval" / "unanswerable.jsonl"
INTENTS = ROOT / "eval" / "intents.jsonl"
FOLLOWUPS = ROOT / "eval" / "followups.jsonl"
PERIODS = ROOT / "eval" / "periods.jsonl"
RESULTS = ROOT / "results"

API_URL = "https://integrate.api.nvidia.com/v1"
# Super depuis la panne d'Ultra (voir Docs/decisions.md) ; FINRAG_ANSWER_MODEL en mesure un autre.
ANSWER_MODEL = os.environ.get(
    "FINRAG_ANSWER_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b"
)
JUDGE_MODEL = "qwen/qwen4-35b-a3b"  # autre famille que le modèle qui répond
EMBED_MODEL = "nvidia/nemotron-3.5-embed-1b"
EMBED_DIM = 1024
# Vecteurs de sens calculés sur la machine, avec les poids publiés par NVIDIA pour le même
# modèle : vecteurs identiques à ceux de l'API (similarité ≥ 0,9999). FINRAG_EMBED=api rétablit l'API.
EMBED_BACKEND = os.environ.get("FINRAG_EMBED", "local")
EMBED_LOCAL = "nvidia/Nemotron-3.5-Embed-1B-BF16"
MODELS = DATA / "models" / "hf"
PLAN_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"  # comprend la question
RERANK_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
REQUESTS_PER_MINUTE = 35


def api_key() -> str:
    """Lit la clé dans l'environnement, sinon dans .env."""
    key = os.environ.get("NVIDIA_API_KEY", "")
    env = ROOT / ".env"
    if not key and env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "NVIDIA_API_KEY":
                key = value.strip().strip("\"'")
    if not key:
        raise RuntimeError("NVIDIA_API_KEY absente : copier .env.example en .env")
    return key
