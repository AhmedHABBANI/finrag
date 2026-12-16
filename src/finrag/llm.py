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


def chat(
    model: str, messages: list[dict], max_tokens: int = 8000, attempts: int = 5
) -> dict:
    """Renvoie {content, finish_reason, usage, seconds}. Seules les réponses complètes sont gardées.

    `seconds` est la durée de l'appel d'origine, même quand la réponse vient du cache.
    """
    body = {
        "model": model,
        "messages": messages,
        "temperature": 0,
        "max_tokens": max_tokens,
    }
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    cached = LLM_CACHE / f"{digest}.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))

    error = ""
    for attempt in range(attempts):
        _wait_for_slot()
        start = time.monotonic()
        try:
            response = httpx.post(
                f"{API_URL}/chat/completions",
                json=body,
                headers={"Authorization": f"Bearer {api_key()}"},
                timeout=240,
            )
        except httpx.TransportError as exc:
            error = type(exc).__name__
        else:
            if response.status_code == 200:
                data = response.json()
                choice = data["choices"][0]
                result = {
                    "content": choice["message"].get("content") or "",
                    "finish_reason": choice["finish_reason"],
                    "usage": data.get("usage") or {},
                    "seconds": round(time.monotonic() - start, 2),
                }
                if result["content"] and result["finish_reason"] == "stop":
                    LLM_CACHE.mkdir(parents=True, exist_ok=True)
                    cached.write_text(
                        json.dumps(result, ensure_ascii=False), encoding="utf-8"
                    )
                    return result
                error = f"réponse incomplète ({result['finish_reason']})"
            else:
                error = f"HTTP {response.status_code}: {response.text[:200]}"
                if response.status_code not in RETRY_STATUS:
                    break
        time.sleep(min(60, 5 * 2**attempt))
    raise RuntimeError(f"{model} : {error}")


def parse_json(text: str) -> dict | None:
    """Extrait l'objet JSON d'une réponse, même entourée de texte ou de balises."""
    start, end = text.find("{"), text.rfind("}")
    try:
        value = json.loads(text[start : end + 1]) if start >= 0 else None
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None
