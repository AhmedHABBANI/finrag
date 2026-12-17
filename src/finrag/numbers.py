"""Repère les nombres d'un texte et vérifie qu'ils figurent sur une page."""

import re

NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?|\.\d+")


def numbers_in(text: str) -> set[float]:
    found = set()
    for token in NUMBER.findall(text):
        token = token.replace(",", "")
        if token:
            found.add(float(token))
    return found


def on_page(value: float, page_text: str) -> bool:
    """Vrai si le nombre, signe ignoré, est écrit sur la page.

    L'extraction PDF coupe parfois un nombre (« 1, 577 ») : on tolère les espaces à partir de
    quatre chiffres, où une coïncidence est peu probable.
    """
    value = abs(value)
    if value in numbers_in(page_text):
        return True
    digits = f"{value:g}" if value < 1e6 else f"{value:.0f}"
    if len(digits.replace(".", "")) < 4:
        return False
    spaced = r"[,\s]*".join(re.escape(c) for c in digits)
    return re.search(rf"(?<![\d.]){spaced}(?![\d])", page_text) is not None


def supported(value: float, decimals: int, sources: set[float]) -> bool:
    """Vrai si `value` est l'arrondi d'un nombre source, à un changement d'échelle près."""
    return any(
        round(source * scale, decimals) == value
        for source in sources
        for scale in (1, 100, 1e-3, 1e-6, 1e-9, 1e3, 1e6)
    )


def unsupported_numbers(text: str, sources: set[float]) -> list[str]:
    """Nombres du texte sans source. Années, dates et petits entiers sont ignorés."""
    missing = []
    for token in NUMBER.findall(text):
        clean = token.replace(",", "").rstrip(".")
        value = float(clean)
        decimals = len(clean.partition(".")[2])
        is_year = decimals == 0 and "," not in token and 1900 <= value <= 2100
        if is_year or (decimals == 0 and value <= 100):
            continue
        if not supported(value, decimals, sources):
            missing.append(token)
    return missing
