"""Recherche ancree dans le corpus (RAG, partie 'retrieval') : BM25 + citations + refus.

Usage :
    python backend/rag.py "What is a truth table?" --level S4
    python backend/rag.py "Who won the World Cup?"          # -> refus (hors corpus)

Aucune dependance externe. Les embeddings (optionnels) s'ajoutent plus tard sans changer l'API.
Le tuteur ne lit QUE les chunks 'tutor_eligible' des manuels du corpus (jamais les benchmarks).
"""
import argparse
import json
import math
import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DIR = os.path.join(ROOT, "data", "processed")
TUTOR_FILES = ["Computer_Science_S4_SB_chunks.jsonl", "ICT_S2_SB_chunks.jsonl"]

STOP = set("""a an the of to in on at for from by with and or but if then than so as is are was were be been being
do does did done have has had it its this that these those there here what which who whom whose when where why how
can could should would will shall may might must not no yes i you he she we they me my your our their them us
about into over under between through during before after above below up down out off again further once
any each few more most other some such only own same too very also just both all me please tell explain
give mean means meant define definition example examples use used using called""".split())

KNOWN_DF = 5
TOKEN_RE = re.compile(r"[a-z0-9]+(?:\+\+)?|c\+\+|#include")


IRREGULAR = {"viruses": "virus", "viruse": "virus", "bases": "base", "databases": "database", "analyses": "analysis"}


def stem(w: str) -> str:
    if w in IRREGULAR:
        return IRREGULAR[w]
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("sses"):
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")) and len(w) > 3:
        return w[:-1]
    for suf in ("ing", "ed"):
        if w.endswith(suf) and len(w) > len(suf) + 3:
            return w[: -len(suf)]
    return w


# Mots vides qui deviennent des termes techniques selon le contexte : "if statement", "for loop",
# "do while", "AND gate", "logical OR". Ailleurs ("used for", "this or that") ils restent ignores.
GATE_WORDS = {"gate", "gates", "operator", "operators", "operation", "logic", "function", "expression"}
LOGIC_PREV = {"logical", "boolean", "bitwise"}


def _keep_stop_word(w: str, toks: list, i: int) -> bool:
    nxt = toks[i + 1] if i + 1 < len(toks) else ""
    prev = toks[i - 1] if i > 0 else ""
    if w == "if":
        return True
    if w == "for":
        return nxt in ("loop", "loops", "statement")
    if w == "do":
        return nxt == "while"
    if w in ("and", "or", "not"):
        return nxt in GATE_WORDS or prev in LOGIC_PREV
    return False


def tokenize(text: str, drop_stop: bool = True) -> list:
    toks = TOKEN_RE.findall(text.lower())
    if drop_stop:
        toks = [t for i, t in enumerate(toks) if t not in STOP or _keep_stop_word(t, toks, i)]
    return [stem(t) for t in toks]


@dataclass
class Hit:
    chunk: dict
    score: float
    coverage: float            # part (ponderee par l'idf) des termes de la question retrouvee dans ce chunk
    matched: list = field(default_factory=list)

    def citation(self) -> str:
        c = self.chunk
        unit = f"Unit {c['unit']}: {c['unit_title']}" if c.get("unit") else c.get("unit_title") or ""
        sec = f", section {c['section']}" if c.get("section") else ""
        return f"{c['subject']} {c['level']} ({c['source']}), {unit}{sec}, page {c['printed_page']}"


@dataclass
class Result:
    answerable: bool
    hits: list
    reason: str = ""


class Retriever:
    def __init__(self, chunks: list, k1: float = 1.5, b: float = 0.75, known_df: int = KNOWN_DF):
        self.chunks, self.k1, self.b, self.known_df = chunks, k1, b, known_df
        self.docs = []
        for c in chunks:
            # le titre d'unite et la section pesent dans la recherche (ajoutes une fois au texte)
            toks = tokenize(f"{c.get('unit_title') or ''} {c.get('section') or ''} {c['text']}")
            self.docs.append(Counter(toks))
        self.lens = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lens) / max(len(self.lens), 1)
        self.df = Counter()
        self.inv = defaultdict(list)
        for i, d in enumerate(self.docs):
            for t in d:
                self.df[t] += 1
                self.inv[t].append(i)
        self.n = len(chunks)

    def idf(self, t: str) -> float:
        n = self.df.get(t, 0)
        return math.log(1 + (self.n - n + 0.5) / (n + 0.5))

    def known_ratio(self, query: str) -> float:
        q = list(dict.fromkeys(tokenize(query)))
        if not q:
            return 0.0
        return sum(1 for t in q if self.df.get(t, 0) >= self.known_df) / len(q)

    def search(self, query: str, k: int = 5, level=None, units=None, types=None) -> list:
        q = list(dict.fromkeys(tokenize(query)))
        if not q:
            return []
        scores = defaultdict(float)
        for t in q:
            idf = self.idf(t)
            for i in self.inv.get(t, ()):
                c = self.chunks[i]
                if level and c["level"] != level:
                    continue
                if units and c.get("unit") not in units:
                    continue
                if types and c["content_type"] not in types:
                    continue
                tf = self.docs[i][t]
                denom = tf + self.k1 * (1 - self.b + self.b * self.lens[i] / self.avg)
                scores[i] += idf * tf * (self.k1 + 1) / denom
        total_idf = sum(self.idf(t) for t in q if t in self.df) or 1.0
        hits = []
        for i, s in sorted(scores.items(), key=lambda x: -x[1])[:k]:
            matched = [t for t in q if t in self.docs[i]]
            cov = sum(self.idf(t) for t in matched) / total_idf
            hits.append(Hit(self.chunks[i], s, cov, matched))
        return hits


# Seuils de refus (calibres sur les questions de evaluation/refusal_calibration.json)
MIN_COVERAGE = 0.5      # le meilleur chunk doit contenir >= 50 % des termes importants de la question
MIN_SCORE = 4.0         # et un score BM25 minimal
_KNOWN_DF_DOC = 5      # un terme est 'connu du programme' s'il apparait dans >= 5 chunks
MIN_KNOWN_RATIO = 0.6   # au moins 60 % des termes de la question doivent etre connus du programme


def load_chunks(data_dir: str = DEFAULT_DIR, files=None) -> list:
    chunks = []
    for name in files or TUTOR_FILES:
        path = os.path.join(data_dir, name)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                c = json.loads(line)
                if c.get("tutor_eligible") and c["content_type"] != "index":
                    chunks.append(c)
    return chunks


def answerable(hits: list, known_ratio: float = 1.0, min_score: float = MIN_SCORE) -> tuple:
    if not hits:
        return False, "aucun terme de la question dans le corpus"
    if known_ratio < MIN_KNOWN_RATIO:
        return False, f"termes inconnus du programme ({known_ratio:.2f} < {MIN_KNOWN_RATIO})"
    top = hits[0]
    if top.coverage < MIN_COVERAGE:
        return False, f"couverture trop faible ({top.coverage:.2f} < {MIN_COVERAGE})"
    if top.score < min_score:
        return False, f"score trop faible ({top.score:.1f} < {min_score})"
    return True, ""


def retrieve(retriever: Retriever, question: str, level: str = "S4", k: int = 4, units=None,
             min_score: float = MIN_SCORE) -> Result:
    hits = retriever.search(question, k=k, level=level, units=units)
    ok, why = answerable(hits, retriever.known_ratio(question), min_score)
    return Result(ok, hits if ok else [], why)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--level", default="S4")
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--data", default=DEFAULT_DIR)
    ap.add_argument("--debug", action="store_true")
    a = ap.parse_args()
    r = Retriever(load_chunks(a.data))
    res = retrieve(r, a.question, a.level, a.k)
    if a.debug:
        for h in r.search(a.question, k=a.k, level=a.level):
            print(f"[debug] score={h.score:.1f} cov={h.coverage:.2f} {h.chunk['id']}")
    if not res.answerable:
        print("Je ne trouve pas la reponse dans le programme.", f"({res.reason})")
        return
    for h in res.hits:
        print(f"\n[{h.citation()}]  score={h.score:.1f} couverture={h.coverage:.2f}")
        print(h.chunk["text"][:350].replace("\n", " "))


if __name__ == "__main__":
    main()
