"""Texte natif fiable pour les manuels REB (S4 et S2).

Defauts constates sur Computer_Science_S4_SB.pdf :
1. Chaque page porte une couche de texte parasite : la table des matieres (page iii).
2. Sur la plupart des pages, certaines polices ont une table de correspondance cassee :
   les caracteres sortent decales de 29 positions (U+0003 = espace, 'H' = 'e').

Ce module reste compatible avec l'ancienne version (memes noms de fonctions) :
compare_ocr.py, make_scan_sample.py et indexes.py continuent de fonctionner.
"""
import re
import subprocess
from collections import Counter

PRINTED_OFFSET = 11  # S4 : page imprimee n == page PDF n + 11 (valeur par defaut, voir detect_offset)
TOC_PDF_PAGE = 5


def pdf_to_printed(pdf_page: int, offset: int = PRINTED_OFFSET) -> int:
    return pdf_page - offset


def printed_to_pdf(printed_page: int, offset: int = PRINTED_OFFSET) -> int:
    return printed_page + offset


# --------------------------------------------------------------------------- lecture brute
def raw_text(pdf: str, page: int) -> str:
    out = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-raw", pdf, "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
    return out.stdout


def all_raw_pages(pdf: str) -> list:
    """Un seul appel a pdftotext pour tout le document. Index 0 = page PDF 1."""
    out = subprocess.run(["pdftotext", "-raw", pdf, "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
    pages = out.stdout.split("\f")
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return pages


# --------------------------------------------------------------------------- texte parasite
def overlay_lines(pdf: str) -> set:
    """Ancienne methode : lignes de la page TOC_PDF_PAGE (valable pour le S4)."""
    return {l.strip() for l in raw_text(pdf, TOC_PDF_PAGE).splitlines() if l.strip()}


def detect_overlay(pages_raw: list, samples: int = 10, min_share: float = 0.6) -> set:
    """Detecte les lignes presentes sur la plupart des pages (couche parasite).

    On echantillonne des pages reparties dans le document. Une ligne qui revient sur
    au moins `min_share` des pages echantillonnees (hors numeros de page) est parasite.
    """
    n = len(pages_raw)
    if n < 30:
        return set()
    idx = [int(n * (0.15 + 0.7 * i / (samples - 1))) for i in range(samples)]
    counts = Counter()
    for i in idx:
        for l in {x.strip() for x in pages_raw[i].splitlines() if len(x.strip()) > 2}:
            counts[l] += 1
    need = max(2, int(samples * min_share))
    return {l for l, c in counts.items() if c >= need and not l.isdigit()}


# --------------------------------------------------------------------------- reparation
# Caracteres speciaux de polices cassees (releves sur les 389 pages du S4) :
SPECIALS = {
    chr(191): "fi", "\u00c0": "fl", "\u0d75": "ff", "\u0d76": "ffi", "\u0e71": "ff",
    "\u00b3": "\u201c", "\u00b4": "\u201d", "\u00b6": "\u2019", "\u00b5": "\u2018",
    "\u028c": "\u03c0", "\u00ee": "\u00d7", "\x87": "\u00b7",
}
LIGATURES = {k: v for k, v in SPECIALS.items() if v in ("fi", "fl", "ff", "ffi")}  # compat. ancienne version
_SEP = re.compile(r"[ \x03]+")
_UPPERISH = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_")


def fix_ligatures(line: str) -> str:
    return "".join(SPECIALS.get(c, c) for c in line)


_KEEP_RE = re.compile(r"^[A-Z][A-Z0-9+/-]*$")
_OPERATOR_RE = re.compile(r"^[!=<>&|]{2,3}$")


def build_keep(pages_raw: list, min_count: int = 2) -> frozenset:
    """Mots 'majuscules' reels du document : ceux qui reviennent dans des lignes sans U+0003.
    Ils ne doivent pas etre decales (ex. AND, CPU, A, B, Q, INPUTS)."""
    from collections import Counter
    c = Counter()
    for t in pages_raw:
        for line in t.splitlines():
            if "\x03" in line:
                continue
            for tok in line.split():
                tok = tok.rstrip(".,;:)")
                if _KEEP_RE.match(tok):
                    c[tok] += 1
    return frozenset(w for w, n in c.items() if n >= min_count and w)


def _token_garbled(tok: str, keep) -> bool:
    core = "".join(ch for ch in tok if ch not in SPECIALS)
    if not core:
        return False
    if any(ord(ch) > 94 for ch in core):
        return False                      # contient des minuscules : mot deja correct
    if tok in keep or tok.rstrip(".,;:)") in keep or _OPERATOR_RE.match(tok):
        return False
    has_ctrl = any(4 <= ord(ch) <= 31 for ch in core)
    # '$%&\'#"' sont les codes casses de A, B, C, D... (et presque jamais du vrai texte)
    return has_ctrl or any(ch in _UPPERISH or ch in "$%&'#\"" for ch in core)


def _shift(tok: str) -> str:
    return "".join(SPECIALS.get(c) or (chr(ord(c) + 29) if ord(c) <= 94 else c) for c in tok)


def repair_line(line: str, keep=frozenset()) -> str:
    """Repare une ligne a polices cassees, mot par mot.

    U+0003 est l'espace des polices cassees ; leurs caracteres sont decales de 29.
    Une ligne peut melanger mots casses et mots corrects (et vrais espaces) : on decide
    donc pour chaque mot. Les mots en majuscules reels (voir build_keep) sont preserves.
    """
    marked = "\x03" in line or any(4 <= ord(c) <= 31 for c in line)
    if not marked:
        return fix_ligatures(line)
    toks = [t for t in _SEP.split(line.strip(" \x03")) if t]
    flags = [_token_garbled(t, keep) for t in toks]
    many = sum(flags) >= 3
    out = []
    for t, g in zip(toks, flags):
        if not g and many and t == "D":     # 'D' isole dans une phrase casse = article 'a'
            g = True
        out.append(_shift(t) if g else fix_ligatures(t))
    return " ".join(out)


_CID = re.compile(r"\(cid:(\d+)\)")


def fix_cid(text: str) -> str:
    """Cellules de tableaux lues par pdfplumber : '(cid:85)' -> caractere reel (decalage 29)."""
    return _CID.sub(lambda m: " " if m.group(1) == "3" else chr(int(m.group(1)) + 29), text)


def garble_ratio(text: str) -> float:
    return text.count("\x03") / max(len(text), 1)


_CTRL = re.compile(r"[\x00-\x08\x0b\x0e-\x1f\x7f]")


def residual_noise(text: str) -> float:
    """Part de caracteres de controle restants apres reparation (0 = propre)."""
    return len(_CTRL.findall(text)) / max(len(text), 1)


_FRAGMENT = re.compile(r"\S+")


def is_fragment_noise(line: str) -> bool:
    """Ligne de fragments du type 'Co Comp mput uter er F Fun' (ombre du titre d'ouverture d'unite)."""
    toks = _FRAGMENT.findall(line)
    if len(toks) < 6:
        return False
    return sum(len(t) for t in toks) / len(toks) <= 2.6


def _norm_words(s: str) -> set:
    return set(re.findall(r"[a-z+]+", s.lower().replace("&", "and")))


def is_running_header(line: str, printed: int, unit_title: str) -> bool:
    """'Computer Architecture and Assembly 20' ou '20 Computer Architecture...' en haut de page."""
    s = line.strip()
    num = str(printed)
    if not unit_title or not (s.endswith(num) or s.startswith(num)):
        return False
    rest = s[: -len(num)] if s.endswith(num) else s[len(num):]
    w, t = _norm_words(rest), _norm_words(unit_title)
    return bool(w) and len(w & t) / len(w) >= 0.7 and len(rest) <= len(unit_title) + 12


def strip_running_header(line: str, printed: int, unit_title: str) -> str:
    """Retire 'Computer Architecture and Assembly 20' collee au debut ou a la fin d'une ligne."""
    if not unit_title:
        return line
    tw, num = _norm_words(unit_title), str(printed)
    toks = line.split()

    def is_title_tok(t):
        return bool(_norm_words(t)) and _norm_words(t) <= tw

    m = 0
    while m < len(toks) and is_title_tok(toks[m]):
        m += 1
    if m >= 2 and m < len(toks) and toks[m] == num:
        return " ".join(toks[m + 1:])
    if toks and toks[0] == num:
        k = 1
        while k < len(toks) and is_title_tok(toks[k]):
            k += 1
        if k - 1 >= 2:
            return " ".join(toks[k:])
    m = 0
    while m < len(toks) and is_title_tok(toks[-1 - m]):
        m += 1
    if m >= 2 and len(toks) > m and toks[-1 - m] == num:
        return " ".join(toks[: len(toks) - m - 1])
    return line


def clean_page_text(raw: str, overlay: set, printed: int = None, repair: bool = True,
                    keep=frozenset(), unit_title: str = None) -> str:
    lines = [l for l in raw.splitlines() if l.strip() and l.strip() not in overlay]
    if repair:
        lines = [repair_line(l, keep) for l in lines]
    lines = [_CTRL.sub("", l).rstrip() for l in lines]
    lines = [l.strip() for l in lines if l.strip()]
    if printed is not None and lines:  # en-tete courant : numero et/ou titre d'unite, en tete ou en pied
        tw = _norm_words(unit_title or "")
        def title_only(l):
            w = _norm_words(l)
            return len(w) >= 2 and w <= tw
        for _ in range(4):
            if lines and (lines[0] == str(printed) or (unit_title and title_only(lines[0]))):
                lines = lines[1:]
            if lines and (lines[-1] == str(printed) or (unit_title and title_only(lines[-1]))):
                lines = lines[:-1]
    if printed is not None and unit_title:
        lines = [strip_running_header(l, printed, unit_title) for l in lines]
        lines = [l for l in lines if l.strip()]
    lines = [l for l in lines if not is_fragment_noise(l)]
    return "\n".join(lines)


def native_text(pdf: str, page: int, overlay=None, repair=True, keep=frozenset()) -> str:
    overlay = overlay if overlay is not None else overlay_lines(pdf)
    lines = [l for l in raw_text(pdf, page).splitlines() if l.strip() and l.strip() not in overlay]
    if repair:
        lines = [repair_line(l, keep) for l in lines]
    return "\n".join(lines)


# --------------------------------------------------------------------------- pagination
def detect_offset(pages_raw: list, search=range(8, 45), minimum_votes: int = 6):
    """Decalage page PDF - page imprimee, par vote sur le numero imprime en tete/pied de page.

    Retourne (offset, votes). offset est None si le vote est trop faible.
    """
    votes = Counter()
    for p in search:
        if p > len(pages_raw):
            break
        lines = [l.strip() for l in pages_raw[p - 1].splitlines() if l.strip()]
        edge = lines[:2] + lines[-2:]
        nums = {int(l) for l in edge if l.isdigit() and len(l) <= 3}
        for n in nums:
            votes[p - n] += 1
    if not votes:
        return None, 0
    off, c = votes.most_common(1)[0]
    return (off, c) if c >= minimum_votes else (None, c)
