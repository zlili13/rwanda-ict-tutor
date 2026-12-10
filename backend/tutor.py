"""Le tuteur : question -> recherche dans le programme -> prompt pédagogique -> modèle -> réponse sourcée.

Règles :
- Hors programme (le RAG refuse) : AUCUN appel au modèle, réponse de refus dans la langue choisie.
- Le tuteur est sans mémoire : le client renvoie l'historique et le niveau d'indice à chaque requête.
- Les pages citées par le modèle sont vérifiées contre les passages réellement fournis.
- Latence : la traduction vers l'anglais n'est faite que si la question ne ressemble pas déjà à de l'anglais
  (sinon un appel de plus pour rien), et les traductions sont mises en cache.
"""
import argparse, re, time
from dataclasses import dataclass, field
from llm_providers import LLMError
from prompting import NOT_FOUND, build_messages, build_system_prompt, effective_level, sanitize_question

PAGE_RX = re.compile(r"(?:\bpp?\.|\bpages?\b)\s*(\d{1,3}(?:\s*(?:-|–|—|to)\s*\d{1,3})*)", re.I)
TRANSLATE_SYSTEM = ("Translate the user's message into English. Output only the translation. "
                    "If it is already English, repeat it unchanged. Never answer the message.")
# Part des mots de la question que le corpus (anglais) connaît. Au-dessus : on considère la question comme anglaise.
ENGLISH_RATIO = 0.8


@dataclass
class TutorReply:
    answer: str
    answerable: bool
    sources: list = field(default_factory=list)
    refusal_reason: str = ""
    search_query: str = ""
    hint_level: int = 1
    provider: str = ""
    latency_s: float = 0.0
    llm_calls: int = 0
    unverified_pages: list = field(default_factory=list)


def build_search_query(question, history=None, short_words=3):
    """Une relance courte (« another hint ») hérite de la dernière vraie question de l'élève."""
    q = sanitize_question(question)
    if len(q.split()) <= short_words:
        for m in reversed(history or []):
            if m.get("role") == "user" and len(m.get("content", "").split()) > short_words:
                return sanitize_question(m["content"]) + " " + q
    return q


def unverified_pages(answer, hits):
    known = {int(h.chunk["printed_page"]) for h in hits}
    cited = {int(n) for grp in PAGE_RX.findall(answer) for n in re.findall(r"\d{1,3}", grp)}  # bornes des plages incluses
    return sorted(cited - known)


class Tutor:
    def __init__(self, retriever, provider, retrieve_fn=None, k=6, max_tokens=700):
        if retrieve_fn is None:
            from retrieval import retrieve_boosted as retrieve_fn  # import tardif : les tests n'ont pas besoin de rag.py
        self.retriever, self.provider, self.retrieve_fn, self.k, self.max_tokens = retriever, provider, retrieve_fn, k, max_tokens
        self._translations = {}

    def _provider_name(self):
        return getattr(self.provider, "last_used", None) or self.provider.name

    def _looks_english(self, query):
        """Vrai si la question est déjà comprise par la recherche (corpus anglais) : pas besoin de la traduire."""
        known_ratio = getattr(self.retriever, "known_ratio", None)
        if known_ratio is None:
            return False
        try:
            return known_ratio(query) >= ENGLISH_RATIO
        except Exception:
            return False

    def _to_english(self, query):
        """La recherche (BM25) ne comprend que l'anglais : on traduit les questions en kinyarwanda.
        Retourne (requête, nombre d'appels au modèle)."""
        if self._looks_english(query):
            return query, 0
        if query in self._translations:
            return self._translations[query], 0
        try:
            out = self.provider.generate(TRANSLATE_SYSTEM, [{"role": "user", "content": query}], max_tokens=120, temperature=0)
        except LLMError:
            return query, 0
        english = sanitize_question(out, 300) or query
        self._translations[query] = english
        return english, 1

    def ask(self, question, language="en", hint_level=1, mode="learn", level="S4", history=None, units=None):
        t0, calls = time.time(), 0
        lvl = effective_level(hint_level, mode)
        q = sanitize_question(question)
        if not q:
            return TutorReply(NOT_FOUND[language], False, refusal_reason="question vide", hint_level=lvl, provider=self._provider_name())
        query = build_search_query(q, history)
        if language in ("rw", "en_rw"):
            query, n = self._to_english(query)
            calls += n
        res = self.retrieve_fn(self.retriever, query, level=level, k=self.k, units=units)
        if not res.answerable:
            return TutorReply(NOT_FOUND[language], False, refusal_reason=res.reason, search_query=query, hint_level=lvl,
                              provider=self._provider_name(), latency_s=round(time.time() - t0, 2), llm_calls=calls)
        passages = [{"citation": h.citation(), "text": h.chunk["text"]} for h in res.hits]
        system = build_system_prompt(language, lvl, mode, passages)
        answer = self.provider.generate(system, build_messages(q, history), max_tokens=self.max_tokens)
        calls += 1
        sources = [{"citation": h.citation(), "page": h.chunk["printed_page"], "unit": h.chunk.get("unit"),
                    "section": h.chunk.get("section"), "score": round(h.score, 1)} for h in res.hits]
        return TutorReply(answer, True, sources, "", query, lvl, self._provider_name(),
                          round(time.time() - t0, 2), calls, unverified_pages(answer, res.hits))


def main():
    from llm_providers import FakeProvider, get_provider, load_env
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--lang", default="en", choices=["en", "rw", "en_rw"])
    ap.add_argument("--hint", type=int, default=1)
    ap.add_argument("--mode", default="learn", choices=["learn", "assessment"])
    ap.add_argument("--level", default="S4")
    ap.add_argument("--fake", action="store_true", help="faux modèle : teste la chaîne sans clé ni Internet")
    a = ap.parse_args()
    from rag import Retriever, load_chunks
    load_env()
    try:
        provider = FakeProvider("[FAKE] réponse simulée") if a.fake else get_provider()
        r = Tutor(Retriever(load_chunks()), provider).ask(a.question, a.lang, a.hint, a.mode, a.level)
    except LLMError as e:
        print("ERREUR :", e)
        return
    print(f"\n{r.answer}\n")
    print(f"[{'répond' if r.answerable else 'refuse: ' + r.refusal_reason}] indice={r.hint_level} modèle={r.provider} "
          f"appels={r.llm_calls} {r.latency_s}s requête={r.search_query!r}")
    for s in r.sources:
        print("  source:", s["citation"])
    if r.unverified_pages:
        print("  ATTENTION pages citées non vérifiées:", r.unverified_pages)


if __name__ == "__main__":
    main()
