"""Test avec le VRAI RAG et les VRAIS chunks (ignoré si data/processed est absent). Faux modèle : pas de réseau."""
import os, sys
import pytest
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "backend"))
rag = pytest.importorskip("rag")
if not os.path.isdir(os.path.join(ROOT, "data", "processed")):
    pytest.skip("data/processed absent", allow_module_level=True)
from llm_providers import FakeProvider
import tutor as tt


@pytest.fixture(scope="module")
def retriever():
    return rag.Retriever(rag.load_chunks())


def test_truth_table_question_is_answered_with_a_cited_page(retriever):
    p = FakeProvider("Think about all the inputs. (Unit 6)")
    r = tt.Tutor(retriever, p).ask("What is a truth table?")
    assert r.answerable and r.sources and len(p.calls) == 1
    assert any(s["unit"] == 6 for s in r.sources) and "truth table" in p.calls[0]["system"].lower()


def test_out_of_scope_question_does_not_reach_the_model(retriever):
    p = FakeProvider()
    r = tt.Tutor(retriever, p).ask("Who won the World Cup in 2018?")
    assert not r.answerable and p.calls == []
