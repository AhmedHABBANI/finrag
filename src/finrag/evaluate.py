"""Évalue la recherche et les réponses sur FinanceBench.

Exemples :
    uv run python -m finrag.evaluate --retrieval-only
    uv run python -m finrag.evaluate --variant hybrid --split dev --name essai
"""

import argparse
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from statistics import median

from finrag.answer import answer
from finrag.bench import load_questions
from finrag.config import ANSWER_MODEL, JUDGE_MODEL, RESULTS
from finrag.judge import judge
from finrag.search import VARIANTS, Searcher


def search(searcher: Searcher, q: dict, k: int, setting: str) -> list[dict]:
    # « single » : le bon rapport est fourni. « shared » : recherche dans tout le corpus.
    docs = {d for d, _ in q["evidence"]} if setting == "single" else None
    return searcher.search(q["question"], k, docs)


def retrieval_metrics(searcher: Searcher, questions: list[dict], setting: str) -> dict:
    hits = Counter()
    ks = (1, 5, 10, 20, 50)
    with ThreadPoolExecutor(8) as pool:
        results = list(
            pool.map(lambda q: search(searcher, q, max(ks), setting), questions)
        )
    for q, pages in zip(questions, results, strict=True):
        found = [(p["doc"], p["page"]) for p in pages]
        gold = set(q["evidence"])
        for k in ks:
            top = set(found[:k])
            hits[f"doc@{k}"] += bool({d for d, _ in top} & {d for d, _ in gold})
            hits[f"page@{k}"] += bool(top & gold)
            hits[f"all_pages@{k}"] += gold <= top
    return {name: round(n / len(questions), 3) for name, n in hits.items()}


def run_question(searcher: Searcher, q: dict, k: int, setting: str) -> dict:
    pages = search(searcher, q, k, setting)
    retrieved = {(p["doc"], p["page"]) for p in pages}
    gold = set(q["evidence"])
    row = {
        "id": q["id"],
        "split": q["split"],
        "type": q["type"],
        "retrieved": sorted(retrieved),
        "evidence_retrieved": gold <= retrieved,
    }
    try:
        row |= answer(q["question"], pages)
        if row["abstain"]:
            row["outcome"] = "abstain"
        else:
            correct = judge(q["question"], q["gold"], row["answer"])
            row["outcome"] = "correct" if correct else "incorrect"
            cited = set(row["citations"])
            row["citation_hit"] = bool(cited & gold)
            row["citations_valid"] = bool(cited) and cited <= retrieved
    except RuntimeError as exc:
        row |= {"outcome": "error", "error": str(exc)}
    return row


def share(rows: list[dict], key: str) -> float | None:
    return round(sum(bool(r.get(key)) for r in rows) / len(rows), 3) if rows else None


def summarize(rows: list[dict]) -> dict:
    def outcomes(subset: list[dict]) -> dict:
        counts = Counter(r["outcome"] for r in subset)
        return {"n": len(subset)} | {
            o: counts[o] for o in ("correct", "incorrect", "abstain", "error")
        }

    answered = [r for r in rows if r["outcome"] in ("correct", "incorrect")]
    timed = [r for r in rows if "seconds" in r]
    return {
        "all": outcomes(rows),
        "accuracy": round(sum(r["outcome"] == "correct" for r in rows) / len(rows), 3),
        "accuracy_when_answered": (
            round(sum(r["outcome"] == "correct" for r in answered) / len(answered), 3)
            if answered
            else None
        ),
        "citation_hit": share(answered, "citation_hit"),
        "citations_valid": share(answered, "citations_valid"),
        "by_type": {
            t: outcomes([r for r in rows if r["type"] == t]) for t in types(rows)
        },
        "by_split": {
            s: outcomes([r for r in rows if r["split"] == s]) for s in ("dev", "test")
        },
        "by_evidence_retrieved": {
            str(v): outcomes([r for r in rows if r["evidence_retrieved"] is v])
            for v in (True, False)
        },
        "parse_errors": sum(bool(r.get("parse_error")) for r in rows),
        "median_seconds": median(r["seconds"] for r in timed) if timed else None,
        "median_tokens": median(r["tokens"] for r in timed) if timed else None,
    }


def types(rows: list[dict]) -> list[str]:
    return sorted({r["type"] for r in rows})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--setting", choices=("shared", "single"), default="shared")
    parser.add_argument("--variant", choices=VARIANTS, default=VARIANTS[-1])
    parser.add_argument(
        "--split", choices=("dev", "test"), help="par défaut : les deux"
    )
    parser.add_argument("--retrieval-only", action="store_true")
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--name", help="enregistre l'exécution dans results/<name>/")
    args = parser.parse_args()

    questions = [q for q in load_questions() if args.split in (None, q["split"])][
        : args.limit
    ]
    searcher = Searcher(args.variant)
    metrics = {"retrieval": retrieval_metrics(searcher, questions, args.setting)}
    rows = []
    if not args.retrieval_only:
        with ThreadPoolExecutor(args.workers) as pool:
            for row in pool.map(
                lambda q: run_question(searcher, q, args.k, args.setting), questions
            ):
                rows.append(row)
                print(
                    len(rows),
                    row["id"],
                    row["outcome"],
                    row.get("error", ""),
                    flush=True,
                )
        metrics["answers"] = summarize(rows)

    report = {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "variant": args.variant,
        "setting": args.setting,
        "split": args.split or "all",
        "k": args.k,
        "questions": len(questions),
        "rerank_failures": len(searcher.rerank_failures),
        "answer_model": None if args.retrieval_only else ANSWER_MODEL,
        "judge_model": None if args.retrieval_only else JUDGE_MODEL,
        **metrics,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.name:
        out = RESULTS / args.name
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        if rows:
            (out / "answers.jsonl").write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                encoding="utf-8",
            )


if __name__ == "__main__":
    main()
