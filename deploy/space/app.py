"""Space Hugging Face : télécharge les données privées, puis sert l'API finrag sous /api/.

Un Space ZeroGPU gratuit n'accepte que Gradio : les routes FastAPI de finrag sont ajoutées à
l'application Gradio. Les vecteurs de sens sont calculés sur le processeur, sans quota de carte.
"""

import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

# Limites d'usage de la démo (finrag/limits.py) ; une variable du Space peut les changer.
os.environ.setdefault("FINRAG_LIMIT_PER_HOUR", "10")
os.environ.setdefault("FINRAG_LIMIT_PER_DAY", "200")

for name in ("HF_TOKEN", "NVIDIA_API_KEY"):
    if not os.environ.get(name):
        sys.exit(
            f"Secret {name} missing: add it in the Space settings (Variables and secrets)."
        )

from huggingface_hub import snapshot_download

start = time.time()
snapshot_download(
    os.environ.get("FINRAG_DATA_REPO", "ahmedhabbani/finrag-data"),
    repo_type="dataset",
    local_dir=ROOT / "data",
    token=os.environ["HF_TOKEN"],
)
print(f"Data ready in {time.time() - start:.0f} s", flush=True)

import gradio as gr
import spaces
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute
from starlette.middleware import Middleware

from finrag import api
from finrag.embed import embed_local


def warm() -> None:
    """Charge l'index et le modèle de vecteurs avant la première question."""
    start = time.time()
    api.get_engine()
    embed_local(["warm up"], "query")
    print(f"Engine ready in {time.time() - start:.0f} s", flush=True)


@spaces.GPU(duration=10)
def gpu_name() -> str:
    """ZeroGPU exige au moins une fonction de ce type ; l'API ne s'en sert pas."""
    import torch

    return torch.cuda.get_device_name(0)


threading.Thread(target=warm, daemon=True).start()

routes = [
    r for r in api.app.routes if isinstance(r, APIRoute) and r.path.startswith("/api/")
]
middleware = [
    Middleware(
        CORSMiddleware,
        allow_origins=os.environ.get(
            "FINRAG_WEB_ORIGIN", "http://localhost:3000"
        ).split(","),
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
]

with gr.Blocks(title="finrag API") as demo:
    gr.Markdown(
        "# finrag API\n"
        "Backend of finrag: questions about SEC filings, answered with the page of every figure. "
        "The routes are under `/api/` and are called by the web app."
    )

demo.launch(ssr_mode=False, app_kwargs={"routes": routes, "middleware": middleware})
