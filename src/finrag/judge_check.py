"""Mesure l'accord entre le juge automatique et les notes humaines publiées par FinanceBench.

Fichiers attendus dans data/financebench/results/ (dossier `results` du dépôt FinanceBench).
"""

import json
import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from finrag.config import BENCH, JUDGE_MODEL, RESULTS
from finrag.judge import judge

LABELS = {"Correct Answer": True, "Incorrect Answer": False}
PER_LABEL = 75


def load_labelled() -> list[dict]:
    rows = []
    for path in sorted((BENCH / "results").glob("*.jsonl")):
        with path.open(encoding="utf-8") as f:
            rows += [json.loads(line) for line in f]
    return rows


def main() -> None:
    rows = load_labelled()
    rng = random.Random(0)
    sample = []
    for label in LABELS:
        sample += rng.sample([r for r in rows if r["label"] == label], PER_LABEL)

    def verdict(r: dict) -> bool:
        return judge(r["question"], str(r["gold_answer"]), r["model_answer"])

    with ThreadPoolExecutor(8) as pool:
        verdicts = list(pool.map(verdict, sample))

    human = [LABELS[r["label"]] for r in sample]
    table = Counter(zip(human, verdicts, strict=True))
    report = {
        "judge_model": JUDGE_MODEL,
        "n": len(sample),
        "agreement": round((table[True, True] + table[False, False]) / len(sample), 3),
        "human_correct_judge_incorrect": table[True, False],
        "human_incorrect_judge_correct": table[False, True],
    }
    print(json.dumps(report, indent=2))
    for r, h, v in zip(sample, human, verdicts, strict=True):
        if h != v:
            print(
                f"\n{r['model_name']} {r['eval_mode']} {r['financebench_id']} humain={h} juge={v}"
            )
            print(
                f"  attendu : {r['gold_answer']}\n  réponse : {r['model_answer'][-400:]}"
            )
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "judge_check.json").write_text(
        json.dumps(report, indent=2) + "\n", "utf-8"
    )


if __name__ == "__main__":
    main()
