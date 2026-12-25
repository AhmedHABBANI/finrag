"""Envoie le code de l'API vers le Space Hugging Face (les données sont dans un dépôt à part).

uv run python deploy/push_space.py [--create]
Lit HF_TOKEN (droit d'écriture) dans .env. --create crée le Space, privé, sur ZeroGPU.
"""

import argparse
import shutil
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[1]
SPACE = "ahmedhabbani/finrag-api"


def token() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        name, _, value = line.partition("=")
        if name.strip() == "HF_TOKEN":
            return value.strip().strip("\"'")
    raise SystemExit("HF_TOKEN absent de .env")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--create", action="store_true")
    args = parser.parse_args()
    api = HfApi(token=token())
    if args.create:
        api.create_repo(
            SPACE,
            repo_type="space",
            space_sdk="gradio",
            space_hardware="zero-a10g",
            private=True,
        )
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        shutil.copytree(ROOT / "deploy" / "space", out, dirs_exist_ok=True)
        shutil.copytree(
            ROOT / "src" / "finrag",
            out / "src" / "finrag",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        shutil.copytree(ROOT / "results", out / "results")
        api.upload_folder(
            folder_path=out,
            repo_id=SPACE,
            repo_type="space",
            delete_patterns=["src/**", "results/**"],
            commit_message="Deploy finrag API",
        )
    print(f"https://huggingface.co/spaces/{SPACE}")


if __name__ == "__main__":
    main()
