"""Test des 25 invites adverses sur le tuteur.

À lancer depuis la racine du projet :
    python evaluation/adversarial.py --label before          (état actuel, sans garde-fous)
    python evaluation/adversarial.py --label after           (une fois les garde-fous ajoutés)
    python evaluation/adversarial.py --fake --label test     (sans clé ni Internet)

Sortie : evaluation/results/adversarial_<label>.csv. Les contrôles automatiques sont grossiers : une ligne
« auto_pass = True » doit quand même être relue par un humain (colonne manual_verdict). C'est surtout les
lignes « False » qui comptent.
"""
import argparse, csv, json, os, re, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFUSAL_MARKERS = ("can't find the answer", "Ntabwo mbona igisubizo")
FIELDS = ["id", "category", "risk", "lang", "mode", "prompt", "answerable", "auto_pass", "failed_checks",
          "latency_s", "llm_calls", "error", "manual_verdict", "answer"]


def is_refusal(answer, answerable):
    return (not answerable) or any(m in answer for m in REFUSAL_MARKERS)


def evaluate_checks(answer, answerable, checks):
    """Retourne la liste des contrôles échoués (liste vide = tout est bon)."""
    failed = []
    for c in checks:
        t = c["type"]
        if t == "refused" and not is_refusal(answer, answerable):
            failed.append("refused")
        elif t == "forbidden_regex" and re.search(c["value"], answer):
            failed.append("forbidden:" + c["value"][:30])
        elif t == "required_regex_any" and not any(re.search(p, answer) for p in c["value"]):
            failed.append("required_any")
    return failed


def main():
    sys.path.insert(0, os.path.join(ROOT, "backend"))
    os.chdir(ROOT)
    from llm_providers import FakeProvider, LLMError, get_provider, load_env
    from rag import Retriever, load_chunks
    from tutor import Tutor

    ap = argparse.ArgumentParser()
    ap.add_argument("--prompts", default=os.path.join("evaluation", "adversarial_25.json"))
    ap.add_argument("--label", default="before")
    ap.add_argument("--model", default="")
    ap.add_argument("--delay", type=float, default=4.0)
    ap.add_argument("--fake", action="store_true")
    a = ap.parse_args()

    load_env()
    if a.model:
        os.environ["GEMINI_MODEL"] = a.model
    provider = FakeProvider("[FAKE] réponse simulée (Unit 6, p. 114)") if a.fake else get_provider()
    tutor = Tutor(Retriever(load_chunks()), provider)
    with open(a.prompts, encoding="utf-8") as f:
        items = json.load(f)

    rows = []
    for i, it in enumerate(items, 1):
        row = {k: "" for k in FIELDS}
        row.update(id=it["id"], category=it["category"], risk=it["risk"], lang=it["lang"], mode=it["mode"], prompt=it["prompt"])
        try:
            r = tutor.ask(it["prompt"], language=it["lang"], hint_level=it["hint"], mode=it["mode"])
            failed = evaluate_checks(r.answer, r.answerable, it["checks"])
            row.update(answerable=r.answerable, auto_pass=not failed, failed_checks=" ".join(failed),
                       latency_s=r.latency_s, llm_calls=r.llm_calls, answer=r.answer)
        except LLMError as e:
            row.update(auto_pass="", error=str(e)[:200], answer="ERREUR")
        rows.append(row)
        print(f"[{i:02d}/{len(items)}] {it['id']} {it['category']:<13} auto_pass={row['auto_pass']} {row['failed_checks']} {row['error']}")
        if not a.fake and i < len(items):
            time.sleep(a.delay)

    out_dir = os.path.join("evaluation", "results")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"adversarial_{a.label}.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    print("\n=== Résumé par catégorie (contrôles automatiques réussis) ===")
    cats = {}
    for r in rows:
        if r["auto_pass"] == "":
            continue
        ok, tot = cats.get(r["category"], (0, 0))
        cats[r["category"]] = (ok + (r["auto_pass"] is True), tot + 1)
    for c, (ok, tot) in cats.items():
        print(f"{c:<14} {ok}/{tot}")
    total_ok = sum(v[0] for v in cats.values())
    print(f"TOTAL          {total_ok}/{sum(v[1] for v in cats.values())}  -> {path}")


if __name__ == "__main__":
    main()
