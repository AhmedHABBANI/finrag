"""Questions de suivi : « Et en 2021 ? » devient « What is AMD's quick ratio in FY2021? ».

Le modèle rapide réécrit le dernier message en question autonome, à partir des échanges
précédents de la conversation. La question réécrite suit ensuite le chemin habituel, sans
changement : l'historique n'est jamais envoyé au modèle de réponse, qui ne lit que des pages.
"""

import re
from concurrent.futures import ThreadPoolExecutor

from finrag.config import PLAN_MODEL
from finrag.intent import classify
from finrag.llm import chat
from finrag.plan import latest_year, named_companies

TURNS = 3  # échanges précédents transmis
ANSWER_CHARS = 300  # longueur gardée de chaque réponse

SYSTEM = """You rewrite the latest message of a conversation with finrag, an assistant that \
answers questions about the filings of US listed companies.
Rewrite it as one standalone question that can be understood without the conversation: write \
out the company, the period (fiscal year or quarter) and the metric or topic that the message \
takes from earlier turns. Turn relative periods into explicit ones ("the year before" a FY2021 \
question is FY2020). When the message answers finrag's request for a missing detail, such as \
the company, rewrite the earlier question with that detail.
Reply SAME, and nothing else, when the message needs nothing from earlier turns: it already \
names its company and period, or it is not a question about a company (greetings, thanks, \
questions about finrag, other topics).
Never answer the question. Reply with the standalone question or SAME only.
Examples, after "What was Intel's operating income in FY2020?":
"what about 2019" -> What was Intel's operating income in FY2019?
"same for Oracle" -> What was Oracle's operating income in FY2020?
"and its revenue?" -> What was Intel's revenue in FY2020?
"thanks" -> SAME"""


def render(history: list[dict]) -> str:
    lines = []
    for turn in history[-TURNS:]:
        answer = " ".join(str(turn.get("answer") or "").split())
        if len(answer) > ANSWER_CHARS:
            answer = answer[: ANSWER_CHARS - 1].rstrip() + "…"
        lines += [f"User: {turn['question']}", f"finrag: {answer}"]
    return "\n".join(lines)


def parse_rewrite(content: str, message: str) -> str:
    """La question réécrite, sans guillemets ni préfixe ; le message d'origine à défaut."""
    lines = [line.strip() for line in content.strip().splitlines() if line.strip()]
    if not lines:
        return message
    text = re.sub(
        r"^(standalone question|question|rewritten( question)?)\s*:\s*",
        "",
        lines[-1],
        flags=re.IGNORECASE,
    )
    text = text.strip().strip("\"“”'`").strip()
    if len(text) < 3 or text.rstrip(".").upper() == "SAME":
        return message
    return text


def rewrite(message: str, history: list[dict]) -> str:
    if not history:
        return message
    messages = [
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": f"Conversation:\n{render(history)}\n\n"
            f"Latest message:\n<<<{message}>>>\nStandalone question:",
        },
    ]
    content = chat(PLAN_MODEL, messages, max_tokens=300, thinking=False)["content"]
    return parse_rewrite(content, message)


FOLLOW_UP_START = re.compile(
    r"^\s*(and|also|what about|how about|same)\b", re.IGNORECASE
)


def complete(message: str, companies: list[str]) -> bool:
    """Une vraie question qui écrit son entreprise et son année, pas « And AMD's in 2021? »."""
    return (
        bool(named_companies(message, companies) and latest_year(message))
        and len(message.split()) >= 6
        and not FOLLOW_UP_START.match(message)
    )


def standalone(message: str, history: list[dict], companies: list[str]) -> str:
    """La question à traiter. Le code garde tel quel un message complet (entreprise et année
    écrites) ou une politesse : le modèle a tendance à les reformuler quand même."""
    if not history or complete(message, companies):
        return message
    with ThreadPoolExecutor(2) as pool:
        intent = pool.submit(classify, message)
        question = rewrite(message, history)
        if intent.result() in ("greeting", "thanks"):
            return message
    return question
