"""Réponse fiable : chiffres sourcés, calculs faits par le code, abstention et vérification.

Le modèle relève les chiffres et écrit les formules. Le code calcule, contrôle que chaque chiffre
figure sur la page citée et insère les résultats dans la réponse.
"""

import re

from finrag.calc import evaluate
from finrag.config import ANSWER_MODEL
from finrag.llm import TruncatedResponse, chat, parse_json
from finrag.numbers import numbers_in, on_page, unsupported_numbers
from finrag.plan import Plan

SYSTEM = """You answer questions about company filings using only the provided pages.
Reply with one JSON object and nothing else:
{
 "status": "answer" or "abstain",
 "inputs": [{"id": "a", "label": "Net sales FY2022", "value": 34229, "unit": "USD millions",
             "doc": "document name", "page": page number}],
 "calculations": [{"id": "r1", "label": "Capex / net sales", "expression": "a / b * 100",
                   "decimals": 1, "unit": "%"}],
 "answer": "concise answer",
 "citations": [{"doc": "document name", "page": page number}]
}
Rules:
- inputs: every figure the answer relies on, copied exactly as printed on its page (34,229 gives \
34229; 8.7% gives 8.7; a figure in parentheses is negative). Never convert or round it.
- calculations: anything not printed on a page (ratio, margin, change, average, sum, unit \
conversion). Use input ids, ids of earlier calculations, numbers, + - * / ( ) abs min max. \
Use an empty list when a printed figure answers the question.
- answer: start with the direct answer. Write {r1} where the result of calculation r1 goes and \
never write a computed figure yourself. State unit, fiscal period, and the definition used when \
a metric has several. If the question fixes a definition, follow it exactly.
- Make sure that words such as increased, improved, higher match the figures.
- If a statement or a form lists every item of a kind, an item missing from it means none or \
zero: answer that, do not abstain.
- A fiscal year named in the question may be labelled differently by the company. Say which \
period you used.
- abstain: when the pages lack the information for the right company and period. Never replace \
it with another company, period or metric. In answer, say what is missing."""


def number(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    text = str(value).replace(",", "").replace("$", "").replace("%", "").strip()
    if re.fullmatch(r"\(.+\)", text):
        text = f"-{text[1:-1]}"
    try:
        return float(text)
    except ValueError:
        return None


def rows(data: dict, key: str) -> list[dict]:
    value = data.get(key)
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def page_key(item: dict) -> tuple[str, int] | None:
    try:
        # Le modèle remplace parfois les « _ » du nom de document par des espaces.
        return str(item["doc"]).replace(" ", "_"), int(item["page"])
    except (KeyError, TypeError, ValueError):
        return None


def check(data: dict, pages: list[dict]) -> dict:
    """Calcule, complète et contrôle la sortie du modèle. `problems` liste les défauts."""
    texts = {(p["doc"], p["page"]): p["text"] for p in pages}
    problems: list[str] = []
    values: dict[str, float] = {}
    inputs, calculations = [], []
    cited = [k for c in rows(data, "citations") if (k := page_key(c)) in texts]

    for item in rows(data, "inputs"):
        name, value, key = (
            str(item.get("id")),
            number(item.get("value")),
            page_key(item),
        )
        if value is None:
            problems.append(f"input {name}: value is not a number")
            continue
        if key not in texts or not on_page(value, texts[key]):
            # Le chiffre est parfois exact mais attribué à la mauvaise page fournie.
            same_doc = [
                k for k in texts if key and k[0] == key[0] and on_page(value, texts[k])
            ]
            if len(same_doc) == 1:
                key = same_doc[0]
            else:
                problems.append(
                    f"input {name}: {item.get('value')} is not printed on page {key}"
                )
        values[name] = value
        inputs.append({**item, "id": name, "value": value, "page_key": key})
        if key in texts:
            cited.append(key)

    results: dict[str, str] = {}
    for item in rows(data, "calculations"):
        name = str(item.get("id"))
        try:
            value = evaluate(str(item.get("expression")), values)
        except ValueError as exc:
            problems.append(f"calculation {name}: {exc}")
            continue
        decimals = item.get("decimals")
        decimals = decimals if type(decimals) is int and 0 <= decimals <= 6 else 2
        values[name] = value
        results[name] = f"{round(value, decimals) + 0.0:,.{decimals}f}"
        calculations.append(
            {**item, "id": name, "value": value, "display": results[name]}
        )

    def fill(match: re.Match) -> str:
        name = match.group(1)
        if name in results:
            return results[name]
        if name in values:
            return f"{values[name]:,.10g}"
        problems.append(f"answer uses {{{name}}}, which is not defined")
        return match.group()

    template = str(data.get("answer") or "")
    answer = re.sub(r"\{(\w+)\}", fill, template)
    cited = list(dict.fromkeys(cited))
    if data.get("status") != "abstain":
        sources = set(map(abs, values.values()))
        for key in cited:
            sources |= numbers_in(texts[key])
        # Seuls les nombres écrits par le modèle sont contrôlés, pas les résultats du code.
        for token in unsupported_numbers(re.sub(r"\{\w+\}", "", template), sources):
            problems.append(
                f"answer: {token} is neither on a cited page nor a calculation"
            )
        if not cited:
            problems.append("no valid citation")
        if not answer:
            problems.append("answer is empty")
    return {
        "answer": answer,
        "abstain": data.get("status") == "abstain",
        "citations": cited,
        "inputs": inputs,
        "calculations": calculations,
        "problems": problems,
    }


def missing_detail(plan: Plan) -> dict | None:
    """Réponse immédiate quand la question ne permet pas de chercher au bon endroit."""
    if plan.companies:
        return None
    if plan.named_company:
        text = (
            f"{plan.named_company} is not among the companies covered by the documents."
        )
        return {"answer": text, "abstain": True}
    return {
        "answer": "Which company is the question about?",
        "abstain": False,
        "clarify": True,
        "missing": "company",
    }


def build_messages(question: str, pages: list[dict]) -> list[dict]:
    context = "\n\n".join(
        f'<page doc="{p["doc"]}" page="{p["page"]}" source="{p["header"]}">\n{p["text"]}\n</page>'
        for p in pages
    )
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"{context}\n\nQuestion: {question}"},
    ]


def reliable_answer(
    question: str, pages: list[dict], model: str = ANSWER_MODEL, thinking: bool = True
) -> dict:
    """Répond, contrôle, et redemande une seule fois une correction si un défaut est trouvé."""
    messages = build_messages(question, pages)
    seconds, tokens, result = 0.0, 0, {}
    for attempt in range(2):
        try:
            reply = chat(model, messages, thinking=thinking)
        except TruncatedResponse:
            # Certains modèles raisonnent au-delà de 8 000 jetons : une seule reprise, plus
            # longue. Les réponses déjà mesurées ne sont pas touchées (elles n'étaient pas coupées).
            reply = chat(model, messages, max_tokens=16000, thinking=thinking)
        seconds += reply["seconds"]
        tokens += reply["usage"].get("total_tokens", 0)
        data = parse_json(reply["content"])
        if data is None:
            result = check({"answer": reply["content"]}, pages)
            result["problems"].append("reply is not valid JSON")
        else:
            result = check(data, pages)
        if not result["problems"] or attempt == 1:
            break
        messages = [
            *messages,
            {"role": "assistant", "content": reply["content"]},
            {
                "role": "user",
                "content": "Automatic checks found these problems:\n- "
                + "\n- ".join(result["problems"])
                + "\nFix them using the pages, or abstain if the figures are not there. "
                "Reply with the full corrected JSON object only.",
            },
        ]
    verified = not result["problems"]
    return {
        **result,
        "attempts": attempt + 1,
        "verified": verified,
        "seconds": round(seconds, 2),
        "tokens": tokens,
    }
