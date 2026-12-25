"""Enregistre les réponses des exemples de la page d'accueil, posés au système en ligne.

uv run python deploy/record_examples.py [--api URL] [--all]

Chaque question est envoyée à l'API comme le ferait le site ; les étapes reçues et l'instant où
chacune arrive sont écrits dans web/lib/examples.json. Le site les rejoue au premier clic, même
quand le serveur dort ou que le fournisseur des modèles est en panne.

Seuls les exemples sans réponse enregistrée sont posés : une question déjà posée au Space
viendrait de son cache, et ses durées ne seraient plus celles d'une vraie réponse.
"""

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "web" / "lib" / "examples.json"
SPACE = "https://ahmedhabbani-finrag-api.hf.space"


def record(api: str, question: str) -> dict:
    steps: dict = {}
    at: dict = {}
    start = time.monotonic()
    name = None
    with httpx.stream(
        "POST",
        f"{api}/api/ask",
        json={"question": question, "mode": "thorough", "history": []},
        timeout=600,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:") and name:
                if name == "error":
                    raise RuntimeError(json.loads(line[5:])["message"])
                steps[name] = json.loads(line[5:])
                at[name] = round(time.monotonic() - start, 1)
    missing = {"plan", "pages", "result"} - steps.keys()
    if missing:
        raise RuntimeError(f"Étapes manquantes : {sorted(missing)}")
    return {
        "date": datetime.now(UTC).date().isoformat(),
        "plan": steps["plan"],
        "pages": steps["pages"],
        "result": steps["result"],
        "at": {k: at[k] for k in ("plan", "pages", "result")},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default=SPACE)
    parser.add_argument(
        "--all",
        action="store_true",
        help="réenregistre aussi les exemples déjà enregistrés",
    )
    args = parser.parse_args()
    examples = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    for example in examples:
        if example["recorded"] and not args.all:
            continue
        recorded = record(args.api, example["question"])
        example["recorded"] = recorded
        result = recorded["result"]
        print(
            f"{example['who']}: {result['status']} en {recorded['at']['result']} s, "
            f"{len(result['citations'])} page(s) citée(s), vérifié : {result['verified']}"
        )
    EXAMPLES.write_text(
        json.dumps(examples, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
