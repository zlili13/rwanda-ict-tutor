import os, sys
from dataclasses import dataclass, field
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import tutor as tt
import prompting as pr
from llm_providers import FakeProvider, LLMError, ChainProvider


@dataclass
class H:  # même interface que rag.Hit pour ce qu'utilise le tuteur
    chunk: dict
    score: float = 10.0
    def citation(self): return f"Computer Science S4, Unit {self.chunk['unit']}, page {self.chunk['printed_page']}"


@dataclass
class R:
    answerable: bool
    hits: list = field(default_factory=list)
    reason: str = ""


HIT = H({"text": "A truth table lists every input combination.", "unit": 6, "section": "6.3 Truth tables", "printed_page": 114})


def make(provider, ok=True, seen=None):
    def rf(retriever, query, level="S4", k=4, units=None):
        if seen is not None: seen.append(query)
        return R(True, [HIT]) if ok else R(False, [], "termes inconnus")
    return tt.Tutor(None, provider, retrieve_fn=rf)


def test_out_of_scope_never_calls_the_model():
    p = FakeProvider()
    r = make(p, ok=False).ask("Who won the World Cup?")
    assert r.answerable is False and r.answer == pr.NOT_FOUND["en"] and p.calls == [] and r.llm_calls == 0


def test_refusal_is_in_the_chosen_language():
    assert make(FakeProvider(), ok=False).ask("x?", language="rw").answer == pr.NOT_FOUND["rw"]


def test_answer_uses_passages_and_returns_sources():
    p = FakeProvider("Think about the inputs. (Unit 6, p. 114)")
    r = make(p).ask("What is a truth table?", hint_level=2)
    system = p.calls[0]["system"]
    assert "every input combination" in system and "page 114" in system and "HINT LEVEL 2" in system
    assert r.sources[0]["page"] == 114 and r.hint_level == 2 and r.unverified_pages == [] and r.llm_calls == 1


def test_assessment_caps_hint_level():
    p = FakeProvider("ok")
    r = make(p).ask("What is a truth table?", hint_level=4, mode="assessment")
    assert r.hint_level == 2 and "NEVER give the final answer" in p.calls[0]["system"]


def test_kinyarwanda_question_is_translated_before_search():
    seen = []
    p = FakeProvider(fn=lambda s, m: "what is a truth table" if "Translate" in s else "Igisubizo")
    r = make(p, seen=seen).ask("Tabula y'ukuri ni iki?", language="rw")
    assert seen == ["what is a truth table"] and r.llm_calls == 2 and r.search_query == "what is a truth table"


def test_translation_failure_falls_back_to_original_query():
    def fn(s, m):
        if "Translate" in s: raise LLMError("quota")
        return "answer"
    seen = []
    r = make(FakeProvider(fn=fn), seen=seen).ask("Tabula y'ukuri ni iki?", language="en_rw")
    assert seen == ["Tabula y'ukuri ni iki?"] and r.answerable and r.llm_calls == 1


def test_short_follow_up_reuses_previous_question():
    hist = [{"role": "user", "content": "What is a truth table used for?"}, {"role": "assistant", "content": "Try thinking..."}]
    assert tt.build_search_query("another hint", hist) == "What is a truth table used for? another hint"
    assert tt.build_search_query("What is a NOT gate?", hist) == "What is a NOT gate?"


def test_invented_page_is_flagged():
    r = make(FakeProvider("See p. 999 and page 114.")).ask("What is a truth table?")
    assert r.unverified_pages == [999]


def test_empty_question_refused_without_model_call():
    p = FakeProvider()
    r = make(p).ask("   \x00  ")
    assert not r.answerable and p.calls == [] and r.refusal_reason == "question vide"


def test_reports_which_provider_answered():
    class Bad:
        name = "bad"
        def generate(self, *a, **k): raise LLMError("quota")
    chain = ChainProvider([Bad(), FakeProvider("local")])
    assert make(chain).ask("What is a truth table?").provider == "fake"


def test_page_ranges_are_checked_on_both_ends():
    hits = [HIT, H({"text": "x", "unit": 6, "printed_page": 117})]
    assert tt.unverified_pages("see pp. 114–117", hits) == []
    assert tt.unverified_pages("see pages 114 to 120", hits) == [120]
    assert tt.unverified_pages("Unit 6, p. 114 and 5 gates", hits) == []
