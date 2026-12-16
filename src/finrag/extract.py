"""Extrait le texte des PDF, page par page."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pypdfium2 as pdfium

from finrag.config import BENCH, PAGES


def extract_pdf(path: Path) -> list[dict]:
    """Renvoie une entrée par page, numérotée à partir de 1 ; liste vide si le PDF est illisible."""
    try:
        pdf = pdfium.PdfDocument(path)
    except pdfium.PdfiumError:
        return []
    try:
        return [
            {
                "doc": path.stem,
                "page": i + 1,
                "text": pdf[i].get_textpage().get_text_bounded(),
            }
            for i in range(len(pdf))
        ]
    finally:
        pdf.close()


def main() -> None:
    paths = sorted((BENCH / "pdfs").glob("*.pdf"))
    if not paths:
        raise SystemExit(f"Aucun PDF dans {BENCH / 'pdfs'}")
    PAGES.parent.mkdir(parents=True, exist_ok=True)
    tmp = PAGES.with_suffix(".tmp")
    total = 0
    unreadable = []
    with ProcessPoolExecutor() as pool, tmp.open("w", encoding="utf-8") as out:
        for path, pages in zip(paths, pool.map(extract_pdf, paths), strict=True):
            if not pages:
                unreadable.append(path.stem)
            total += len(pages)
            for page in pages:
                out.write(json.dumps(page, ensure_ascii=False) + "\n")
    tmp.replace(PAGES)
    print(f"{len(paths) - len(unreadable)} PDF, {total} pages -> {PAGES}")
    if unreadable:
        print(f"PDF illisibles, exclus : {', '.join(unreadable)}")


if __name__ == "__main__":
    main()
