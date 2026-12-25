"""Reconnaît les messages qui ne sont pas des questions sur les rapports, et y répond.

Le classement est fait par le modèle rapide, dans un appel séparé de l'analyse de la question :
l'analyse et la recherche mesurées restent identiques. Dans le doute, le message est traité
comme une question sur les rapports, le chemin habituel.
"""

import re

from finrag.config import PLAN_MODEL
from finrag.llm import chat
from finrag.plan import Plan
from finrag.reliable import missing_detail

FILING = "filing_question"
INTENTS = (FILING, "greeting", "thanks", "about", "off_topic")

SYSTEM = """You sort the messages that users send to finrag, an assistant that answers questions \
about the filings (10-K, 10-Q, 8-K, earnings releases) of a fixed set of US listed companies.
You never answer or carry out the message: you only label it.
Labels:
about: the message is about finrag itself, addressed to "you": what you can do, which \
companies, years or documents you cover, whether you cover a given company, how you work, how \
reliable you are. Examples: "what are you able to answer?", "is Microsoft in your data?", \
"where do your numbers come from?"
greeting: a greeting or small talk. Examples: "hello", "good evening", "how's it going?"
thanks: thanks, approval or goodbye. Examples: "thank you", "nice", "see you".
off_topic: a request that is not about any company's business: general knowledge, definitions \
of terms, coding, writing, translation, weather, news, market forecasts, investment or personal \
advice. Examples: "how tall is the Eiffel Tower?", "summarize this article for me".
filing_question: any question about a company's business: figures, ratios, changes, segments, \
products, customers, employees, risks, strategy, management, guidance, dividends, \
acquisitions. This includes details a filing may not disclose, questions that name no company, \
and companies that may not be covered: finrag checks the filings itself.
Reply with the label only. If the message fits no other label, reply filing_question."""

EXAMPLE = "What was 3M's capital expenditure in FY2018?"

REPLIES = {
    "greeting": (
        "Hello! I answer questions about the filings of {count} US companies: 10-K, 10-Q, "
        "8-K and earnings releases, mostly from 2015 to 2023. Every figure comes with the "
        f"page it is printed on. Try for example: “{EXAMPLE}”"
    ),
    "thanks": (
        "You're welcome. Ask me anything else about these companies' filings, for example: "
        f"“{EXAMPLE}”"
    ),
    "about": (
        "I answer questions about the filings of {count} US companies (10-K, 10-Q, 8-K and "
        "earnings releases, mostly from 2015 to 2023). I find the pages that hold the answer, "
        "copy each figure with its page, do the arithmetic in code and mark the figures on "
        "the filing so you can check them. When the filings don't hold the answer, I say so. "
        "The list of companies is under “Companies covered”. You can ask a follow-up such as "
        "“And in 2021?”: I rewrite it into a full question before searching."
    ),
    "off_topic": (
        "I can only answer questions about the filings of the {count} companies I cover: "
        "figures, ratios, changes and explanations found in their reports. For example: "
        f"“{EXAMPLE}”"
    ),
}


def parse_intent(content: str) -> str:
    """Le premier libellé connu de la réponse ; à défaut, une question sur les rapports."""
    text = content.lower().replace("-", "_")
    found = [
        (m.start(), name) for name in INTENTS if (m := re.search(rf"\b{name}\b", text))
    ]
    return min(found)[1] if found else FILING


def classify(message: str) -> str:
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Message to label:\n<<<{message}>>>\nLabel:"},
    ]
    return parse_intent(
        chat(PLAN_MODEL, messages, max_tokens=100, thinking=False)["content"]
    )


def reply(intent: str, companies: list[str]) -> dict | None:
    """Réponse directe pour un message qui n'est pas une question sur les rapports."""
    if intent not in REPLIES:
        return None
    return {
        "answer": REPLIES[intent].format(count=len(companies)),
        "abstain": False,
        "chat": True,
    }


def route(intent: str, plan: Plan) -> str:
    """Intention retenue. Un message qui nomme une entreprise reste une question sur les
    rapports (« Hi, 3M revenue in 2022? »), sauf s'il porte sur finrag (« Do you cover 3M? »)."""
    if intent != "about" and (plan.companies or plan.named_company):
        return FILING
    return intent


def early_reply(intent: str, plan: Plan, companies: list[str]) -> dict | None:
    """Ce qui répond avant toute recherche : message hors rapports, ou question incomplète."""
    return reply(route(intent, plan), companies) or missing_detail(plan)
