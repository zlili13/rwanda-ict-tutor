"""Extraction et decoupage (chunking) des manuels REB en JSONL avec metadonnees.

Usage (depuis la racine du projet) :
    python ingestion/extract.py --pdf data/raw/Computer_Science_S4_SB.pdf --out data/processed --no-ocr
    python ingestion/extract.py --pdf data/raw/ICT_S2_SB.pdf --out data/processed --no-ocr

Sortie : <nom>_chunks.jsonl (un chunk par ligne) et <nom>_chunks.report.json.
Chaque chunk porte : id, subject, level, unit, unit_title, section, printed_page, pdf_page,
source, content_type (text | code | table | glossary | index), method (native | ocr | table),
tutor_eligible, flags, text.
"""
import argparse
import json
import logging
import os
import re
import sys
import time
from collections import Counter

for _name in ("pdfminer", "pdfplumber"):
    logging.getLogger(_name).setLevel(logging.ERROR)  # couleurs CMYK non gerees : sans importance

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdf_text as P  # noqa: E402
from manuals import manual_for  # noqa: E402

MAX_CHARS = 1100        # taille maximale d'un chunk de texte
TARGET_CHARS = 650      # on coupe volontiers au-dela, a une fin de phrase
MIN_NATIVE_CHARS = 150  # en dessous, avec des images : page probablement une capture d'ecran
TABLE_MAX_CHARS = 1500

SECTION_RE = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){1,3})\.?\s+([A-Z][^\n]{2,90})$")
GLOSSARY_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9 /()'+.,&-]{0,60}?):\s+(\S.*)$")
CODE_HINT_RE = re.compile(
    r"^\s*(#include|using\s+namespace|int\s+main|cout|cin|return\b|for\s*\(|while\s*\(|if\s*\(|else\b|do\b|"
    r"switch\s*\(|case\b|break;|\{|\}|//|<[a-z]+[ >/]|</[a-z]+>)")
CODE_STRONG_RE = re.compile(r";\s*$|[{}]|<<|>>|^\s*#\w+")


# --------------------------------------------------------------------------- unites
def unit_for(printed: int, cfg: dict):
    """(numero, titre) de l'unite d'une page imprimee, ou (None, 'Glossary'/'Index'/None)."""
    idx = cfg.get("index_start")
    glo = cfg.get("glossary_start")
    if idx and printed >= idx:
        return None, "Index"
    if glo and printed >= glo:
        return None, "Glossary"
    current = None
    for n, title, start in cfg["units"]:
        if printed >= start:
            current = (n, title)
    return current if current else (None, None)


def content_kind(printed: int, cfg: dict) -> str:
    idx, glo = cfg.get("index_start"), cfg.get("glossary_start")
    if idx and printed >= idx:
        return "index"
    if glo and printed >= glo:
        return "glossary"
    return "text"


# --------------------------------------------------------------------------- texte -> blocs
def looks_like_code_line(line: str) -> bool:
    return bool(CODE_HINT_RE.match(line)) or bool(CODE_STRONG_RE.search(line))


def split_code_blocks(lines: list):
    """Separe les lignes en [('text'|'code', [lignes])]. Un bloc de code = >= 3 lignes
    consecutives de type code dont au moins la moitie sont franchement du code."""
    flags = [looks_like_code_line(l) for l in lines]
    blocks, i = [], 0
    while i < len(lines):
        if flags[i]:
            j = i
            while j < len(lines) and flags[j]:
                j += 1
            run = lines[i:j]
            strong = sum(1 for l in run if CODE_STRONG_RE.search(l))
            if len(run) >= 3 and strong * 2 >= len(run):
                blocks.append(("code", run))
            else:
                blocks.append(("text", run))
            i = j
        else:
            j = i
            while j < len(lines) and not flags[j]:
                j += 1
            blocks.append(("text", lines[i:j]))
            i = j
    merged = []
    for kind, ls in blocks:  # fusionne les blocs 'text' adjacents
        if merged and merged[-1][0] == kind == "text":
            merged[-1][1].extend(ls)
        else:
            merged.append((kind, list(ls)))
    return merged


def section_of(line: str):
    m = SECTION_RE.match(line.strip())
    if m and not line.strip().endswith("."):
        return f"{m.group(1)} {m.group(2).strip()}"
    return None


def chunk_text_lines(lines: list, section: str = None):
    """Regroupe des lignes en chunks <= MAX_CHARS, coupes de preference en fin de phrase
    et toujours avant un titre de section. Retourne ([(texte, section)], derniere_section)."""
    chunks, cur, size, cur_sec = [], [], 0, section
    for line in lines:
        new_sec = section_of(line)
        if cur and (new_sec or size + len(line) > MAX_CHARS
                    or (size >= TARGET_CHARS and cur[-1].rstrip().endswith((".", ":", "?", "!")))):
            chunks.append((" ".join(cur), cur_sec))
            cur, size = [], 0
            cur_sec = section
        if new_sec:
            section = cur_sec = new_sec
        cur.append(line.strip())
        size += len(line) + 1
    if cur:
        chunks.append((" ".join(cur), cur_sec))
    return [(t, s) for t, s in chunks if len(t) >= 25], section


def split_glossary(lines: list):
    """Entrees 'Terme: definition' (la definition peut continuer sur les lignes suivantes)."""
    entries, cur = [], None
    for line in lines:
        m = GLOSSARY_RE.match(line.strip())
        if m and (cur is None or (cur["text"].rstrip().endswith((".", "!", "?")) or len(cur["text"]) > 0)):
            if cur:
                entries.append(cur)
            cur = {"term": m.group(1).strip(), "text": line.strip()}
        elif cur:
            cur["text"] += " " + line.strip()
    if cur:
        entries.append(cur)
    return entries


# --------------------------------------------------------------------------- tableaux
def format_table(rows: list) -> str:
    out = []
    for r in rows:
        cells = [P.fix_ligatures(P.fix_cid(c or "")).replace("\n", " ").strip() for c in r]
        out.append(" | ".join(cells))
    return "\n".join(out)


def table_is_clean(rows: list, page_w: float, bbox) -> bool:
    if not rows or len(rows) < 2 or max(len(r) for r in rows) < 2:
        return False
    x0, top, x1, bottom = bbox
    if x0 < 0 or x1 > page_w + 1:          # tableau hors page (artefact)
        return False
    cells = [c for r in rows for c in r]
    filled = sum(1 for c in cells if c and c.strip())
    if filled / max(len(cells), 1) < 0.5:
        return False
    if any(c and re.search(r"\.{5,}", c) for c in cells):
        return False
    return True


def split_table(rows: list):
    """Decoupe un grand tableau en morceaux de <= TABLE_MAX_CHARS en repetant l'en-tete."""
    header, body = rows[0], rows[1:]
    parts, cur = [], []
    for r in body:
        trial = format_table([header] + cur + [r])
        if cur and len(trial) > TABLE_MAX_CHARS:
            parts.append(format_table([header] + cur))
            cur = []
        cur.append(r)
    if cur or not parts:
        parts.append(format_table([header] + cur))
    return parts


def overlay_signature(pdf, pages_idx):
    """Signature des caracteres parasites : (texte, x, y) communs a plusieurs pages de contenu."""
    def sig(c):
        return (c["text"], round(c["x0"], 1), round(c["top"], 1))
    sets = []
    for i in pages_idx:
        if i < len(pdf.pages):
            sets.append({sig(c) for c in pdf.pages[i].chars})
            pdf.pages[i].flush_cache()
    common = set.intersection(*sets) if sets else set()
    return common if len(common) >= 200 else set()


def page_tables(pl_page, common):
    """Tableaux propres d'une page pdfplumber, apres retrait des caracteres parasites."""
    if common:
        pl_page = pl_page.filter(
            lambda o: o.get("object_type") != "char"
            or (o["text"], round(o["x0"], 1), round(o["top"], 1)) not in common)
    found = []
    for t in pl_page.find_tables():
        rows = t.extract()
        if table_is_clean(rows, pl_page.width, t.bbox):
            found.append(rows)
    pl_page.flush_cache()
    return found


# --------------------------------------------------------------------------- OCR
def ocr_page(pdf_path: str, pdf_page: int) -> str:
    import subprocess
    import tempfile
    import pytesseract
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        base = os.path.join(d, "p")
        subprocess.run(["pdftoppm", "-f", str(pdf_page), "-l", str(pdf_page), "-r", "200", "-png", pdf_path, base],
                       check=True, capture_output=True)
        png = [f for f in os.listdir(d) if f.endswith(".png")][0]
        return pytesseract.image_to_string(Image.open(os.path.join(d, png)), lang="eng", config="--psm 6")


# --------------------------------------------------------------------------- pipeline
def extract(pdf_path: str, out_dir: str, use_ocr: bool = True, with_tables: bool = True):
    t0 = time.time()
    key, cfg = manual_for(pdf_path)
    source = os.path.basename(pdf_path)
    raw_pages = P.all_raw_pages(pdf_path)
    n_pages = len(raw_pages)

    offset, votes = P.detect_offset(raw_pages)
    offset_source = "detected"
    if offset is None:
        offset, offset_source = cfg["offset"], "config"
    elif offset != cfg["offset"]:
        print(f"ATTENTION : decalage detecte {offset} != configure {cfg['offset']} (on garde le detecte)")
    overlay = P.detect_overlay(raw_pages)
    keep = P.build_keep(raw_pages)

    pl = common = None
    if with_tables:
        import pdfplumber
        pl = pdfplumber.open(pdf_path)
        mid = [int(n_pages * f) for f in (0.15, 0.3, 0.45, 0.6, 0.75)]
        common = overlay_signature(pl, mid)

    chunks, flags_report = [], Counter()
    unreadable, ocr_pages, section = [], [], None
    first_pdf = max(1, 1 + offset)  # page imprimee 1
    counters = Counter()

    for pdf_page in range(first_pdf, n_pages + 1):
        printed = pdf_page - offset
        unit, unit_title = unit_for(printed, cfg)
        kind = content_kind(printed, cfg)
        if unit is None and kind == "text":
            continue  # avant la 1re unite
        if unit != counters.get("last_unit"):
            section = None
            counters["last_unit"] = unit
        text = P.clean_page_text(raw_pages[pdf_page - 1], overlay, printed=printed, keep=keep, unit_title=unit_title)
        method, flags = "native", []

        if P.residual_noise(text) > 0.02:
            flags.append("residual_noise")
        n_images = 0
        if pl:
            n_images = len(pl.pages[pdf_page - 1].images)
        if len(text) < MIN_NATIVE_CHARS and (n_images > 0 or not text):
            unreadable.append(printed)
            flags.append("low_native_text")
            if use_ocr:
                try:
                    o = ocr_page(pdf_path, pdf_page)
                    if len(o.strip()) > len(text):
                        text, method = o.strip(), "ocr"
                        ocr_pages.append(printed)
                except Exception as e:  # tesseract absent, etc.
                    flags.append(f"ocr_failed:{type(e).__name__}")
        if not text.strip():
            continue

        lines = [l for l in text.splitlines() if l.strip()]
        base = {"subject": cfg["subject"], "level": cfg["level"], "unit": unit, "unit_title": unit_title,
                "printed_page": printed, "pdf_page": pdf_page, "source": source}
        low = method == "ocr" or "low_native_text" in flags or "residual_noise" in flags

        def add(ctype, body, meth, extra=None, eligible=None, sec=None):
            counters[(printed, "n")] += 1
            cid = f"{cfg['level']}-{'u%02d' % unit if unit else ctype}-p{printed:03d}-{counters[(printed, 'n')]:02d}"
            rec = {"id": cid, **base, "section": sec if sec is not None else section, "content_type": ctype, "method": meth,
                   "tutor_eligible": (ctype != "index" and not low) if eligible is None else eligible,
                   "flags": sorted(set(flags)), "chars": len(body), "text": body}
            if extra:
                rec.update(extra)
            chunks.append(rec)

        if kind == "index":
            add("index", " ".join(lines), method, eligible=False)
        elif kind == "glossary":
            for e in split_glossary(lines):
                add("glossary", e["text"], method, {"term": e["term"]})
        else:
            for btype, blines in split_code_blocks(lines):
                if btype == "code":
                    add("code", "\n".join(blines), method)
                else:
                    pieces, section = chunk_text_lines(blines, section)
                    for c, sec in pieces:
                        add("text", c, method, sec=sec)

        if pl and kind == "text" and method == "native":
            for rows in page_tables(pl.pages[pdf_page - 1], common):
                for part in split_table(rows):
                    add("table", part, "table", eligible=not low)
        if pl:
            pl.pages[pdf_page - 1].flush_cache()

    if pl:
        pl.close()
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(source)[0]
    out_jsonl = os.path.join(out_dir, f"{stem}_chunks.jsonl")
    with open(out_jsonl, "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    ids = [c["id"] for c in chunks]
    by_type = Counter(c["content_type"] for c in chunks)
    report = {
        "source": source, "offset": offset, "offset_source": offset_source, "offset_votes": votes,
        "overlay_lines": len(overlay), "overlay_chars_filtered": len(common) if common else 0,
        "units": [{"unit": n, "title": t, "printed_start": s} for n, t, s in cfg["units"]],
        "glossary_start": cfg.get("glossary_start"), "index_start": cfg.get("index_start"),
        "pages": n_pages, "chunks": len(chunks), "by_type": dict(by_type),
        "tutor_eligible_chunks": sum(1 for c in chunks if c["tutor_eligible"]),
        "ocr_pages": ocr_pages, "unreadable_pages": unreadable,
        "duplicate_ids": len(ids) - len(set(ids)), "seconds": round(time.time() - t0, 1),
    }
    with open(os.path.join(out_dir, f"{stem}_chunks.report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out", default="data/processed")
    ap.add_argument("--no-ocr", action="store_true", help="n'utilise pas Tesseract")
    ap.add_argument("--no-tables", action="store_true", help="n'extrait pas les tableaux (plus rapide)")
    a = ap.parse_args()
    rep = extract(a.pdf, a.out, use_ocr=not a.no_ocr, with_tables=not a.no_tables)
    print(json.dumps({k: v for k, v in rep.items() if k != "units"}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
