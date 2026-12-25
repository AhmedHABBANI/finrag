"""Client NVIDIA avec cache disque, limite de débit et reprises."""

import hashlib
import json
import threading
import time

import httpx

from finrag.config import API_URL, LLM_CACHE, REQUESTS_PER_MINUTE, api_key

RETRY_STATUS = {408, 429, 500, 502, 503, 504}

_lock = threading.Lock()
_next_slot = 0.0


def _wait_for_slot() -> None:
    global _next_slot
    with _lock:
        now = time.monotonic()
        slot = max(now, _next_slot)
        _next_slot = slot + 60 / REQUESTS_PER_MINUTE
    time.sleep(slot - now)


class IncompleteResponse(Exception):
    """Réponse vide ou coupée : à redemander."""


def post(path: str, body: dict, check=None, attempts: int = 5) -> dict:
    """Appelle l'API avec reprises. `check` peut lever IncompleteResponse pour relancer."""
    error = ""
    for attempt in range(attempts):
        _wait_for_slot()
        try:
            response = httpx.post(
                f"{API_URL}/{path}",
                json=body,
                headers={"Authorization": f"Bearer {api_key()}"},
                timeout=240,
            )
            if response.status_code == 200:
                data = response.json()
                if check:
                    check(data)
                return data
            error = f"HTTP {response.status_code}: {response.text[:200]}"
            if response.status_code not in RETRY_STATUS:
                break
        except (httpx.TransportError, IncompleteResponse) as exc:
            error = f"{type(exc).__name__} {exc}"
        time.sleep(min(60, 5 * 2**attempt))
    raise RuntimeError(f"{body['model']} : {error}")


class TruncatedResponse(RuntimeError):
    """La réponse a atteint max_tokens : le modèle a raisonné trop longtemps."""


def _check_complete(data: dict) -> None:
    choice = data["choices"][0]
    if choice["finish_reason"] == "length":
        # À température 0, redemander donnerait presque toujours la même coupure.
        raise TruncatedResponse(f"{data.get('model')} : réponse coupée par max_tokens")
    if not choice["message"].get("content") or choice["finish_reason"] != "stop":
        raise IncompleteResponse(choice["finish_reason"])


def chat(
    model: str, messages: list[dict], max_tokens: int = 8000, thinking: bool = True
) -> dict:
    """Renvoie {content, finish_reason, usage, seconds}. Seules les réponses complètes sont gardées.

    `seconds` est la durée de l'appel d'origine, même quand la réponse vient du cache. Elle
    comprend l'attente due à la limite de débit et les éventuelles reprises.
    """
    body = {
        "model": model,
        "messages": messages,
        "temperature": 0,
        "max_tokens": max_tokens,
    }
    if not thinking:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    cached = LLM_CACHE / f"{digest}.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))

    start = time.monotonic()
    data = post("chat/completions", body, _check_complete)
    result = {
        "content": data["choices"][0]["message"]["content"],
        "finish_reason": "stop",
        "usage": data.get("usage") or {},
        "seconds": round(time.monotonic() - start, 2),
    }
    LLM_CACHE.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result


def parse_json(text: str) -> dict | None:
    """Extrait l'objet JSON d'une réponse, même entourée de texte ou de balises."""
    start, end = text.find("{"), text.rfind("}")
    try:
        value = json.loads(text[start : end + 1]) if start >= 0 else None
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None
