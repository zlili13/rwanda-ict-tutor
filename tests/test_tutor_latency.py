"""Tests : la traduction vers l'anglais n'est faite que si nécessaire, et mise en cache. Sans réseau."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from tutor import Tutor, TRANSLATE_SYSTEM


class StubProvider:
    name = "stub"

    def __init__(self):
        self.translate_calls = 0
        self.answer_calls = 0

    def generate(self, system, messages, max_tokens=700, temperature=None):
        if system == TRANSLATE_SYSTEM:
            self.translate_calls += 1
            return "What is a truth table?"
        self.answer_calls += 1
        return "A truth table lists all outputs (Unit 6, p. 114)."


class StubRetriever:
    def __init__(self, ratio):
        self.ratio = ratio

    def known_ratio(self, question):
        return self.ratio


class StubHit:
    score = 10.0
    chunk = {"printed_page": 114, "unit": 6, "section": "6.3", "text": "A truth table is ..."}

    def citation(self):
        return "Computer Science S4, Unit 6, page 114"


class StubResult:
    answerable = True
    hits = [StubHit()]
    reason = ""


def stub_retrieve(retriever, query, level="S4", k=6, units=None):
    return StubResult()


def make(ratio):
    prov = StubProvider()
    return Tutor(StubRetriever(ratio), prov, retrieve_fn=stub_retrieve), prov


def test_english_question_in_rw_mode_skips_translation():
    tutor, prov = make(ratio=1.0)
    r = tutor.ask("What is a truth table?", language="rw")
    assert prov.translate_calls == 0
    assert r.llm_calls == 1


def test_kinyarwanda_question_is_translated_once():
    tutor, prov = make(ratio=0.2)
    r = tutor.ask("Tabureau y'ukuri ni iki?", language="rw")
    assert prov.translate_calls == 1
    assert r.llm_calls == 2
    assert r.search_query == "What is a truth table?"


def test_translation_is_cached():
    tutor, prov = make(ratio=0.2)
    tutor.ask("Tabureau y'ukuri ni iki?", language="rw")
    r = tutor.ask("Tabureau y'ukuri ni iki?", language="rw", hint_level=2)
    assert prov.translate_calls == 1
    assert r.llm_calls == 1


def test_english_mode_never_translates():
    tutor, prov = make(ratio=0.0)
    tutor.ask("What is a truth table?", language="en")
    assert prov.translate_calls == 0
