"""Texte natif fiable pour les manuels REB (S4).

Deux défauts constatés sur Computer_Science_S4_SB.pdf :
1. Chaque page porte une couche de texte parasite : la table des matières (page iii).
2. Sur la plupart des pages, certaines polices ont une table de correspondance cassée :
   les caractères sortent décalés de 29 positions (U+0003 = espace, 'H' = 'e').
"""
import subprocess

PRINTED_OFFSET = 11  # page imprimée n == page PDF n + 11 (vérifié : imprimée 15 = PDF 26, imprimée 85 = PDF 96)
TOC_PDF_PAGE = 5


def pdf_to_printed(pdf_page: int) -> int:
    return pdf_page - PRINTED_OFFSET


def printed_to_pdf(printed_page: int) -> int:
    return printed_page + PRINTED_OFFSET


def raw_text(pdf: str, page: int) -> str:
    out = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-raw", pdf, "-"],
                         capture_output=True, text=True, check=True)
    return out.stdout


def overlay_lines(pdf: str) -> set:
    return {l.strip() for l in raw_text(pdf, TOC_PDF_PAGE).splitlines() if l.strip()}


# Ligatures et guillemets observés après décalage (inventaire sur les 389 pages de contenu)
LIGATURES = {"¿": "fi", "À": "fl", "൵": "ff", "൶": "ffi", "๱": "ff", "´": "’", "¶": "’", "µ": "‘"}


def fix_ligatures(line: str) -> str:
    return "".join(LIGATURES.get(c, c) for c in line)


def repair_line(line: str) -> str:
    """Décale de +29 les caractères d'une ligne corrompue (détectée par U+0003)."""
    if "\x03" in line:
        line = "".join(chr(ord(c) + 29) if ord(c) <= 94 else c for c in line)
    return fix_ligatures(line)


def garble_ratio(text: str) -> float:
    return text.count("\x03") / max(len(text), 1)


def native_text(pdf: str, page: int, overlay=None, repair=True) -> str:
    overlay = overlay if overlay is not None else overlay_lines(pdf)
    lines = [l for l in raw_text(pdf, page).splitlines() if l.strip() and l.strip() not in overlay]
    if repair:
        lines = [repair_line(l) for l in lines]
    return "\n".join(lines)
