"""Compare l'OCR (Tesseract) au texte natif des mêmes pages.
Usage : python ingestion/compare_ocr.py --src data/raw/Computer_Science_S4_SB.pdf \
          --scan data/processed/s4_scan_sample.pdf
Limite connue : dans le texte natif, l'indice de base est collé au nombre (« 10100101012 » = 1010010101 en base 2)
et la page imprimée apparaît en en-tête ET en pied. Le rappel des nombres écarte donc les numéros de page ;
les indices de base restent à traiter (étape suivante : comparer cellule par cellule avec pdfplumber).
Métriques : CER/WER (sensibles à l'ordre de lecture), rappel de mots et rappel des
nombres/chaînes binaires (insensibles à l'ordre, ce qui compte pour un tableau).
"""
import argparse, csv, glob, json, os, re, subprocess, tempfile, time
from collections import Counter
import pytesseract
from PIL import Image
from rapidfuzz.distance import Levenshtein
from pdf_text import native_text, overlay_lines

NUM = re.compile(r"^(?:[01]{2,}|\d+(?:[.,]\d+)?)$")


def norm(t): return re.sub(r"\s+", " ", t).strip()


def recall(ref_tokens, hyp_tokens):
    r, h = Counter(ref_tokens), Counter(hyp_tokens)
    return sum(min(c, h[t]) for t, c in r.items()) / max(sum(r.values()), 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--scan", required=True)
    ap.add_argument("--out", default="evaluation/results/ocr_vs_native.csv")
    ap.add_argument("--psm", nargs="+", type=int, default=[3, 6])
    a = ap.parse_args()
    meta = json.load(open(a.scan.replace(".pdf", ".meta.json")))
    overlay = overlay_lines(a.src)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for m in meta:
            subprocess.run(["pdftoppm", "-r", str(m["dpi"]), "-gray", "-png", "-f", str(m["sample_page"]),
                            "-l", str(m["sample_page"]), a.scan, f"{tmp}/s{m['sample_page']}"], check=True)
            img = Image.open(glob.glob(f"{tmp}/s{m['sample_page']}*.png")[0])
            ref = norm(native_text(a.src, m["pdf_page"], overlay))
            for psm in a.psm:
                t0 = time.time()
                hyp = norm(pytesseract.image_to_string(img, lang="eng", config=f"--psm {psm}"))
                dt = time.time() - t0
                pn = str(m["printed_page"])  # numéro de page : bruit d'en-tête/pied, retiré des deux côtés
                rw, hw = [w for w in ref.split() if w != pn], [w for w in hyp.split() if w != pn]
                rows.append({"category": m["category"], "printed_page": m["printed_page"], "psm": psm,
                             "cer": round(Levenshtein.distance(ref, hyp) / max(len(ref), 1), 3),
                             "wer": round(Levenshtein.distance(rw, hw) / max(len(rw), 1), 3),
                             "word_recall": round(recall(rw, hw), 3),
                             "number_recall": round(recall([w for w in rw if NUM.match(w)],
                                                           [w for w in hw if NUM.match(w)]), 3),
                             "seconds": round(dt, 1)})
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    print("| cat | page | psm | CER | WER | mots | nombres | s |\n|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['category']} | {r['printed_page']} | {r['psm']} | {r['cer']} | {r['wer']} | "
              f"{r['word_recall']} | {r['number_recall']} | {r['seconds']} |")


if __name__ == "__main__":
    main()
