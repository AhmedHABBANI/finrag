"""Limites d'usage de la démo en ligne : par visiteur et par jour, pour protéger la clé NVIDIA.

Désactivées par défaut (site local, évaluations) ; le Space les active avec FINRAG_LIMIT_PER_HOUR et
FINRAG_LIMIT_PER_DAY. Les compteurs sont en mémoire : un redémarrage les remet à zéro.
"""

import os
import threading
import time
from collections import deque
from collections.abc import Callable

from fastapi import Request

HOUR = 3600
DAY = 24 * HOUR


def visitor(request: Request) -> str:
    """Adresse du visiteur. Derrière le relais de Hugging Face, la dernière adresse de
    X-Forwarded-For est celle que le relais a vue ; les précédentes viennent du client et
    peuvent être inventées."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded.strip():
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def wait_text(seconds: float) -> str:
    minutes = max(1, round(seconds / 60))
    if minutes < 60:
        return f"{minutes} minute{'s' if minutes > 1 else ''}"
    hours = round(minutes / 60)
    return f"{hours} hour{'s' if hours > 1 else ''}"


class Limiter:
    """Fenêtres glissantes : n questions par heure et par visiteur, m questions par jour au total."""

    def __init__(
        self,
        per_hour: int | None,
        per_day: int | None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.per_hour = per_hour
        self.per_day = per_day
        self.clock = clock
        self.visitors: dict[str, deque[float]] = {}
        self.everyone: deque[float] = deque()
        self.lock = threading.Lock()

    def refusal(self, who: str) -> str | None:
        """Compte la question et renvoie None si elle passe, sinon la raison du refus."""
        now = self.clock()
        with self.lock:
            while self.everyone and self.everyone[0] <= now - DAY:
                self.everyone.popleft()
            # Les visiteurs sans question depuis une heure ne gardent pas de place en mémoire.
            for other in [
                v
                for v, times in self.visitors.items()
                if not times or times[-1] <= now - HOUR
            ]:
                del self.visitors[other]
            mine = self.visitors.setdefault(who, deque())
            while mine and mine[0] <= now - HOUR:
                mine.popleft()
            if self.per_day is not None and len(self.everyone) >= self.per_day:
                wait = self.everyone[0] + DAY - now if self.everyone else DAY
                return (
                    f"The demo has reached its limit of {self.per_day} questions per day, "
                    f"which keeps it free. Try again in about {wait_text(wait)}."
                )
            if self.per_hour is not None and len(mine) >= self.per_hour:
                wait = mine[0] + HOUR - now if mine else HOUR
                return (
                    f"You have asked {self.per_hour} questions in the last hour, the limit for this "
                    f"free demo. Try again in about {wait_text(wait)}."
                )
            mine.append(now)
            self.everyone.append(now)
            return None


def from_env() -> Limiter:
    def read(name: str) -> int | None:
        value = os.environ.get(name, "").strip()
        return int(value) if value else None

    return Limiter(read("FINRAG_LIMIT_PER_HOUR"), read("FINRAG_LIMIT_PER_DAY"))
