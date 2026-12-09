"""Fabrique s4_scan_sample.pdf : pages du manuel S4 rastérisées SANS couche texte.

ATTENTION (à écrire dans le journal de bord) : scan SYNTHÉTIQUE. Pas de bruit papier,
pas d'inclinaison, pas d'ombre : l'OCR réel sera moins bon que ce que ce test mesure.
Usage : python ingestion/make_scan_sample.py --src data/raw/Computer_Science_S4_SB.pdf
"""
import argparse, glob, json, os, subprocess, tempfile
from PIL import Image
from pdf_text import printed_to_pdf

# (catégorie, page imprimée) : 2 pages par catégorie
DEFAULT_PAGES = [("number_conversion", 90), ("number_conversion", 97),
                 ("truth_table", 117), ("truth_table", 118),
                 ("cpp_code", 185), ("cpp_code", 195)]


def render(src, pdf_page, dpi, tmp):
    prefix = os.path.join(tmp, f"p{pdf_page}")
    subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-png", "-f", str(pdf_page),
                    "-l", str(pdf_page), src, prefix], check=True)
    return Image.open(glob.glob(prefix + "*.png")[0]).copy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", default="data/processed/s4_scan_sample.pdf")
    ap.add_argument("--dpi", type=int, default=250)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    imgs, meta = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for i, (cat, printed) in enumerate(DEFAULT_PAGES):
            pdf_page = printed_to_pdf(printed)
            imgs.append(render(a.src, pdf_page, a.dpi, tmp))
            meta.append({"sample_page": i + 1, "category": cat, "printed_page": printed,
                         "pdf_page": pdf_page, "source_file": os.path.basename(a.src),
                         "dpi": a.dpi, "synthetic": True})
    imgs[0].save(a.out, "PDF", resolution=a.dpi, save_all=True, append_images=imgs[1:])
    json.dump(meta, open(a.out.replace(".pdf", ".meta.json"), "w"), indent=2)
    # garde-fou : le PDF produit ne doit contenir AUCUN texte
    txt = subprocess.run(["pdftotext", a.out, "-"], capture_output=True, text=True).stdout.strip()
    assert txt == "", "La couche texte n'a pas été supprimée !"
    print(f"OK : {a.out} ({len(imgs)} pages, {os.path.getsize(a.out)/1e6:.1f} Mo, sans couche texte)")


if __name__ == "__main__":
    main()
