"""Compare une réponse à la réponse de référence avec un modèle d'une autre famille."""

from finrag.config import JUDGE_MODEL
from finrag.llm import chat, parse_json

SYSTEM = """You grade answers to financial questions against a reference answer.
Correct: same conclusion and same key figures as the reference. Accept rounding, different units \
for the same value, different wording, and extra details that do not contradict the reference.
Incorrect: a key figure or the conclusion differs, is missing, or the answer declines to answer.
Reply with one JSON object and nothing else: {"reason": "one sentence", "correct": true or false}"""


def judge(question: str, gold: str, candidate: str, model: str = JUDGE_MODEL) -> bool:
    content = f"Question: {question}\n\nReference answer: {gold}\n\nAnswer to grade: {candidate}"
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": content},
    ]
    data = parse_json(chat(model, messages)["content"])
    if data is None or not isinstance(data.get("correct"), bool):
        raise RuntimeError("verdict illisible")
    return data["correct"]
