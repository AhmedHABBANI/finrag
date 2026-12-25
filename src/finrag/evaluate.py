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
from finrag.bench import (
    load_followups,
    load_intents,
    load_periods,
    load_questions,
    load_traps,
)
from finrag.config import ANSWER_MODEL, JUDGE_MODEL, PLAN_MODEL, RESULTS
from finrag.followup import standalone
from finrag.intent import FILING, INTENTS, classify, early_reply, route
from finrag.judge import judge
from finrag.period import asks_for_period, missing_period
from finrag.plan import latest_year, make_plan
from finrag.reliable import reliable_answer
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


def produce(
    searcher: Searcher, question: str, pages: list[dict], setting: str, answerer: str
) -> dict:
    if answerer == "simple":
        return answer(question, pages)
    if setting == "shared":
        plan = make_plan(question, searcher.companies)
        early = early_reply(classify(question), plan, searcher.companies)
        if early := early or missing_period(question, plan):
            return {
                "citations": [],
                "verified": True,
                "seconds": 0,
                "tokens": 0,
            } | early
    return reliable_answer(question, pages, thinking=answerer == "reliable")


def run_trap(searcher: Searcher, q: dict, k: int, answerer: str) -> dict:
    """Question sans réponse dans le corpus : la bonne réaction est de ne pas répondre."""
    row = {key: q[key] for key in ("id", "split", "type")}
    try:
        pages = searcher.search(q["question"], k)
        row |= produce(searcher, q["question"], pages, "shared", answerer)
        refused = row["abstain"] or row.get("clarify") or row.get("chat")
        row["outcome"] = "refused" if refused else "answered"
    except RuntimeError as exc:
        row |= {"outcome": "error", "error": str(exc)}
    return row


def summarize_traps(rows: list[dict]) -> dict:
    def counts(subset: list[dict]) -> dict:
        c = Counter(r["outcome"] for r in subset)
        return {"n": len(subset)} | {o: c[o] for o in ("refused", "answered", "error")}

    return {
        "all": counts(rows),
        "by_type": {
            t: counts([r for r in rows if r["type"] == t]) for t in types(rows)
        },
        "by_split": {
            s: counts([r for r in rows if r["split"] == s]) for s in ("dev", "test")
        },
    }


def run_question(
    searcher: Searcher, q: dict, k: int, setting: str, answerer: str
) -> dict:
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
        row |= produce(searcher, q["question"], pages, setting, answerer)
        if row["abstain"]:
            row["outcome"] = "abstain"
        elif row.get("clarify"):
            row["outcome"] = "clarify"
        elif row.get("chat"):
            # Une question de FinanceBench prise pour du bavardage : compté comme non répondu.
            row["outcome"] = "chat"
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
            o: counts[o]
            for o in ("correct", "incorrect", "abstain", "clarify", "chat", "error")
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
        "by_verified": {
            str(v): outcomes([r for r in rows if r.get("verified") is v])
            for v in (True, False)
        },
        "parse_errors": sum(bool(r.get("parse_error")) for r in rows),
        "median_seconds": median(r["seconds"] for r in timed) if timed else None,
        "median_tokens": median(r["tokens"] for r in timed) if timed else None,
    }


def evaluate_intents(split: str | None, workers: int) -> tuple[list[dict], dict]:
    """Classement des messages : jeu écrit pour le projet, et toutes les questions sur les rapports."""
    items = [
        {
            "id": r["id"],
            "split": r["split"],
            "source": "intents",
            "expected": r["intent"],
            "message": r["message"],
        }
        for r in load_intents()
    ] + [
        {
            "id": q["id"],
            "split": q["split"],
            "source": source,
            "expected": FILING,
            "message": q["question"],
        }
        for source, load in (("financebench", load_questions), ("traps", load_traps))
        for q in load()
    ]
    items = [i for i in items if split in (None, i["split"])]
    companies = Searcher("bm25").companies

    def label(item: dict) -> dict:
        intent = classify(item["message"])
        final = route(intent, make_plan(item["message"], companies))
        return item | {
            "classifier": intent,
            "intent": final,
            "ok": final == item["expected"],
        }

    with ThreadPoolExecutor(workers) as pool:
        rows = list(pool.map(label, items))

    def score(subset: list[dict]) -> dict:
        return {"n": len(subset), "correct": sum(r["ok"] for r in subset)}

    report = {
        "by_source": {
            s: score([r for r in rows if r["source"] == s])
            for s in ("intents", "financebench", "traps")
        },
        "by_expected": {
            i: score([r for r in rows if r["expected"] == i]) for i in INTENTS
        },
        "classifier_alone": score(
            [r | {"ok": r["classifier"] == r["expected"]} for r in rows]
        ),
        "confusion": dict(
            Counter(f"{r['expected']} -> {r['intent']}" for r in rows if not r["ok"])
        ),
    }
    return rows, report


def same_text(a: str, b: str) -> bool:
    def norm(text: str) -> str:
        return " ".join(text.split()).strip(" ?.!").casefold()

    return norm(a) == norm(b)


def evaluate_followups(split: str | None, workers: int) -> tuple[list[dict], dict]:
    """Réécriture des questions de suivi : entreprise, année et sujet attendus, ou message
    laissé tel quel quand il se comprend seul."""
    items = [i for i in load_followups() if split in (None, i["split"])]
    companies = Searcher("bm25").companies

    def check(item: dict) -> dict:
        question = standalone(item["message"], item["history"], companies)
        if item.get("unchanged"):
            return item | {
                "rewritten": question,
                "ok": same_text(question, item["message"]),
            }
        found = make_plan(question, companies).companies
        checks = {
            "company_ok": set(found) == set(item["companies"]),
            "year_ok": latest_year(question) == item["year"],
            "topic_ok": any(k in question.lower() for k in item["mentions"]),
        }
        return item | {
            "rewritten": question,
            "found_companies": list(found),
            **checks,
            "ok": all(checks.values()),
        }

    with ThreadPoolExecutor(workers) as pool:
        rows = list(pool.map(check, items))

    def score(subset: list[dict], key: str = "ok") -> dict:
        return {"n": len(subset), "correct": sum(r[key] for r in subset)}

    follow = [r for r in rows if not r.get("unchanged")]
    report = {
        "all": score(rows),
        "by_kind": {
            kind: score([r for r in rows if r["id"].startswith(kind + "_")])
            for kind in dict.fromkeys(r["id"].rsplit("_", 1)[0] for r in rows)
        },
        "follow_ups": {
            key: score(follow, key) for key in ("company_ok", "year_ok", "topic_ok")
        },
    }
    return rows, report


def evaluate_periods(split: str | None, workers: int) -> tuple[list[dict], dict]:
    """Demande de période : questions écrites pour le projet (décision attendue), et
    questions de FinanceBench et pièges qui atteignent ce contrôle (à relire une par une)."""
    items = [
        {"source": "periods", **i}
        for i in load_periods()
        if split in (None, i["split"])
    ] + [
        {
            "source": source,
            "id": q["id"],
            "split": q["split"],
            "question": q["question"],
        }
        for source, load in (("financebench", load_questions), ("traps", load_traps))
        for q in load()
        if split in (None, q["split"])
    ]
    companies = Searcher("bm25").companies

    def check(item: dict) -> dict:
        plan = make_plan(item["question"], companies)
        checked = bool(plan.companies) and plan.year is None and plan.quarter is None
        ask = checked and asks_for_period(item["question"], plan)
        row = item | {"checked": checked, "decision": "ask" if ask else "latest"}
        if "expected" in item:
            row["ok"] = row["decision"] == item["expected"]
        return row

    with ThreadPoolExecutor(workers) as pool:
        rows = list(pool.map(check, items))

    written = [r for r in rows if r["source"] == "periods"]
    report = {
        "periods": {
            e: {
                "n": sum(r["expected"] == e for r in written),
                "correct": sum(r["ok"] for r in written if r["expected"] == e),
            }
            for e in ("ask", "latest")
        },
        "periods_not_checked": [r["id"] for r in written if not r["checked"]],
    }
    for source in ("financebench", "traps"):
        subset = [r for r in rows if r["source"] == source]
        report[source] = {
            "n": len(subset),
            "checked": sum(r["checked"] for r in subset),
            "ask": [r["id"] for r in subset if r["decision"] == "ask"],
        }
    return rows, report


def types(rows: list[dict]) -> list[str]:
    return sorted({r["type"] for r in rows})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--setting", choices=("shared", "single"), default="shared")
    parser.add_argument("--variant", choices=VARIANTS, default=VARIANTS[-1])
    parser.add_argument(
        "--split", choices=("dev", "test"), help="par défaut : les deux"
    )
    parser.add_argument(
        "--answerer",
        choices=("simple", "reliable", "reliable-fast"),
        default="reliable",
    )
    parser.add_argument(
        "--traps", action="store_true", help="questions sans réponse (eval/)"
    )
    parser.add_argument("--retrieval-only", action="store_true")
    parser.add_argument(
        "--intents", action="store_true", help="classement des messages seulement"
    )
    parser.add_argument(
        "--followups", action="store_true", help="réécriture des questions de suivi"
    )
    parser.add_argument(
        "--periods", action="store_true", help="demande de période seulement"
    )
    parser.add_argument("--k", type=int, default=15)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--name", help="enregistre l'exécution dans results/<name>/")
    args = parser.parse_args()

    if args.intents:
        rows, metrics = evaluate_intents(args.split, args.workers)
        for r in rows:
            if not r["ok"]:
                print(
                    r["expected"],
                    "->",
                    r["intent"],
                    "|",
                    r["message"][:100],
                    flush=True,
                )
        save(
            args.name,
            {
                "date": datetime.now(UTC).isoformat(timespec="seconds"),
                "dataset": "intents",
                "split": args.split or "all",
                "model": PLAN_MODEL,
                **metrics,
            },
            rows,
        )
        return

    if args.periods:
        rows, metrics = evaluate_periods(args.split, args.workers)
        for r in rows:
            if r.get("ok") is False or (r["source"] != "periods" and r["checked"]):
                mark = "BAD" if r.get("ok") is False else r["decision"]
                print(mark, r["source"], r["id"], "|", r["question"][:110])
        save(
            args.name,
            {
                "date": datetime.now(UTC).isoformat(timespec="seconds"),
                "dataset": "periods",
                "split": args.split or "all",
                "model": PLAN_MODEL,
                **metrics,
            },
            rows,
        )
        print(json.dumps(metrics))
        return

    if args.followups:
        rows, metrics = evaluate_followups(args.split, args.workers)
        for r in rows:
            print(
                "ok " if r["ok"] else "BAD",
                r["id"],
                "|",
                r["message"],
                "->",
                r["rewritten"],
            )
        save(
            args.name,
            {
                "date": datetime.now(UTC).isoformat(timespec="seconds"),
                "dataset": "followups",
                "split": args.split or "all",
                "model": PLAN_MODEL,
                **metrics,
            },
            rows,
        )
        print(json.dumps(metrics, indent=1))
        return

    source = load_traps() if args.traps else load_questions()
    questions = [q for q in source if args.split in (None, q["split"])][: args.limit]
    searcher = Searcher(args.variant)
    metrics = {}
    if not args.traps:
        metrics["retrieval"] = retrieval_metrics(searcher, questions, args.setting)

    def run(q: dict) -> dict:
        if args.traps:
            return run_trap(searcher, q, args.k, args.answerer)
        return run_question(searcher, q, args.k, args.setting, args.answerer)

    rows = []
    if not args.retrieval_only:
        with ThreadPoolExecutor(args.workers) as pool:
            for row in pool.map(run, questions):
                rows.append(row)
                print(
                    len(rows),
                    row["id"],
                    row["outcome"],
                    row.get("error", ""),
                    flush=True,
                )
        metrics["answers"] = summarize_traps(rows) if args.traps else summarize(rows)

    report = {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "dataset": "unanswerable" if args.traps else "financebench",
        "answerer": args.answerer,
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
    save(args.name, report, rows)


def save(name: str | None, report: dict, rows: list[dict]) -> None:
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if name:
        out = RESULTS / name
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
