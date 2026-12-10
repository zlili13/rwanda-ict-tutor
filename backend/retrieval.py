"""Recherche renforcée pour les questions de définition (« What is X? », « Define X »).

Constat (rag.py, BM25) : pour « What is a truth table? », la définition (p.114, p.115) sort aux rangs 5 et 7,
derrière des exercices qui répètent « truth table ». Ici : on récupère un plus grand lot de candidats,
on donne un bonus aux passages qui contiennent « <terme> is/are/means… », puis on garde les k meilleurs.
Le refus hors programme reste celui de rag.answerable (mêmes seuils).
"""
import argparse, dataclasses, re

DEF_Q = re.compile(r"^\s*(?:what\s+(?:is|are|was|were)|what's|define|definition\s+of|meaning\s+of|explain\s+what\s+(?:is|are))\s+"
                   r"(?:an?\s+|the\s+)?(.+?)\s*[?.!]*\s*$", re.I)
DEF_VERBS = r"(?:is|are|means|refers\s+to|represents|arranges|lists|shows|defines|can\s+be\s+defined\s+as|is\s+defined\s+as)"
MAX_TERM_WORDS = 5


def definition_term(question):
    """'What is a truth table?' -> 'truth table' ; None si ce n'est pas une question de définition."""
    m = DEF_Q.match(question or "")
    if not m:
        return None
    term = re.sub(r"[^\w\s+#'-]", " ", m.group(1)).strip().lower()
    words = term.split()
    return " ".join(words) if 0 < len(words) <= MAX_TERM_WORDS else None


def definition_regex(term):
    # pas de \b au début : le texte extrait colle parfois l'article au mot (« Atruth table is »)
    words = term.split()
    if len(words[-1]) > 3 and words[-1].endswith("s"):
        words[-1] = words[-1][:-1]  # « gates » doit aussi retrouver « a logic gate is »
    return re.compile(r"\s+".join(re.escape(w) for w in words) + r"s?\s+" + DEF_VERBS + r"\b", re.I)


def rerank_definitions(question, hits, bonus_ratio=0.3):
    term = definition_term(question)
    if not term or not hits:
        return list(hits)
    rx, top = definition_regex(term), max(h.score for h in hits)
    out = [dataclasses.replace(h, score=h.score + bonus_ratio * top) if rx.search(h.chunk["text"]) else h for h in hits]
    return sorted(out, key=lambda h: -h.score)


def retrieve_boosted(retriever, question, level="S4", k=6, units=None, min_score=None, pool=12):
    """Même signature que rag.retrieve : le tuteur peut l'utiliser directement."""
    import rag
    hits = retriever.search(question, k=max(pool, k), level=level, units=units)
    top = rerank_definitions(question, hits)[:k]
    ok, why = rag.answerable(top, retriever.known_ratio(question), rag.MIN_SCORE if min_score is None else min_score)
    return rag.Result(ok, top if ok else [], why)


def main():
    import rag
    ap = argparse.ArgumentParser(description="Compare les rangs avant / après renforcement des définitions")
    ap.add_argument("question")
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--level", default="S4")
    a = ap.parse_args()
    r = rag.Retriever(rag.load_chunks())
    before = r.search(a.question, k=a.k, level=a.level)
    after = rerank_definitions(a.question, r.search(a.question, k=max(12, a.k), level=a.level))[:a.k]
    print(f"terme de définition détecté : {definition_term(a.question)!r}\n")
    for title, hs in (("AVANT", before), ("APRÈS", after)):
        print(title)
        for i, h in enumerate(hs, 1):
            print(f"  {i}. {h.score:5.1f}  {h.chunk['id']}  p.{h.chunk['printed_page']}")


if __name__ == "__main__":
    main()
