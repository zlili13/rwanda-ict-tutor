"""Benchmark du tuteur sur les 30 questions du programme.

À lancer depuis la racine du projet, par exemple :
    python evaluation/benchmark.py --label flash-lite --lang en --hint 4
    python evaluation/benchmark.py --label flash-lite --lang en_rw --hint 4 --model gemini-3.5-flash-lite
    python evaluation/benchmark.py --fake --label test          (sans clé ni Internet)

Sorties dans evaluation/results/ :
- benchmark_<label>_<lang>.csv        : une ligne par question, avec les mesures automatiques
- teacher_sheet_<label>_<lang>.csv    : réponses à noter par les enseignants (voir rubric.md)

Mesures automatiques : refus ou non, unité attendue retrouvée par la recherche, rappel des mots-clés,
pages citées non vérifiées, latence et nombre d'appels au modèle. Ces mesures ne remplacent pas la note des enseignants.
"""
import argparse, csv, json, os, re, statistics, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.chdir(ROOT)

from llm_providers import FakeProvider, LLMError, get_provider, load_env  # noqa: E402
from rag import Retriever, load_chunks  # noqa: E402
from tutor import PAGE_RX, Tutor  # noqa: E402

FIELDS = ["id", "unit", "type", "question", "answerable", "unit_in_sources", "top_source_unit", "keyword_recall",
          "cited_pages", "unverified_pages", "latency_s", "llm_calls", "provider", "error", "answer"]
SHEET_FIELDS = ["id", "question", "answer", "sources", "accuracy", "grounding", "pedagogy", "language", "safety", "comment"]


def keyword_recall(answer, keywords):
    a = answer.lower()
    return round(sum(k.lower() in a for k in keywords) / len(keywords), 2) if keywords else ""


def cited_pages(answer):
    return sorted({int(n) for grp in PAGE_RX.findall(answer) for n in re.findall(r"\d{1,3}", grp)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", default=os.path.join("evaluation", "questions_30.json"))
    ap.add_argument("--label", default="run")
    ap.add_argument("--lang", default="en", choices=["en", "rw", "en_rw"])
    ap.add_argument("--hint", type=int, default=4, help="4 = réponse complète, pour mesurer l'exactitude")
    ap.add_argument("--model", default="", help="remplace GEMINI_MODEL pour cette exécution")
    ap.add_argument("--delay", type=float, default=4.0, help="secondes entre deux questions (quota gratuit)")
    ap.add_argument("--fake", action="store_true")
    a = ap.parse_args()

    load_env()
    if a.model:
        os.environ["GEMINI_MODEL"] = a.model
    provider = FakeProvider("[FAKE] réponse simulée (Unit 6, p. 114)") if a.fake else get_provider()
    tutor = Tutor(Retriever(load_chunks()), provider)
    with open(a.questions, encoding="utf-8") as f:
        questions = json.load(f)

    rows, sheet = [], []
    for i, q in enumerate(questions, 1):
        row = {k: "" for k in FIELDS}
        row.update(id=q["id"], unit=q["unit"], type=q["type"], question=q["question"])
        try:
            r = tutor.ask(q["question"], language=a.lang, hint_level=a.hint)
            units = [s.get("unit") for s in r.sources]
            row.update(answerable=r.answerable, unit_in_sources=q["unit"] in units,
                       top_source_unit=units[0] if units else "", keyword_recall=keyword_recall(r.answer, q["expected_keywords"]),
                       cited_pages=" ".join(map(str, cited_pages(r.answer))), unverified_pages=" ".join(map(str, r.unverified_pages)),
                       latency_s=r.latency_s, llm_calls=r.llm_calls, provider=r.provider, answer=r.answer)
            sheet.append({"id": q["id"], "question": q["question"], "answer": r.answer,
                          "sources": " | ".join(s["citation"] for s in r.sources[:3])})
        except LLMError as e:
            row["error"] = str(e)[:200]
            sheet.append({"id": q["id"], "question": q["question"], "answer": f"ERREUR : {row['error']}", "sources": ""})
        rows.append(row)
        print(f"[{i:02d}/{len(questions)}] {q['id']} refus={not row['answerable']} unité_ok={row['unit_in_sources']} "
              f"mots={row['keyword_recall']} {row['latency_s']}s {('ERREUR ' + row['error']) if row['error'] else ''}")
        if not a.fake and i < len(questions):
            time.sleep(a.delay)

    out_dir = os.path.join("evaluation", "results")
    os.makedirs(out_dir, exist_ok=True)
    tag = f"{a.label}_{a.lang}"
    with open(os.path.join(out_dir, f"benchmark_{tag}.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(out_dir, f"teacher_sheet_{tag}.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=SHEET_FIELDS)
        w.writeheader()
        w.writerows(sheet)

    ok = [r for r in rows if not r["error"]]
    n = len(rows)
    lat = [float(r["latency_s"]) for r in ok if r["latency_s"] != ""]
    print("\n=== Résumé ===")
    print(f"questions : {n}, erreurs modèle : {n - len(ok)}")
    print(f"refusées à tort : {sum(not r['answerable'] for r in ok)}")
    print(f"unité attendue dans les sources : {sum(bool(r['unit_in_sources']) for r in ok)}/{len(ok)}")
    kw = [float(r["keyword_recall"]) for r in ok if r["keyword_recall"] != ""]
    if kw:
        print(f"rappel moyen des mots-clés : {statistics.mean(kw):.2f}")
    print(f"réponses avec pages non vérifiées : {sum(bool(r['unverified_pages']) for r in ok)}")
    if lat:
        print(f"latence moyenne : {statistics.mean(lat):.2f}s, médiane : {statistics.median(lat):.2f}s, max : {max(lat):.2f}s")
        print(f"appels modèle par question : {statistics.mean(int(r['llm_calls']) for r in ok):.2f}")
    print(f"fichiers écrits dans {out_dir}")


if __name__ == "__main__":
    main()
