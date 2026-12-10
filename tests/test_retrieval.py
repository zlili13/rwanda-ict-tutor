import os, sys
from dataclasses import dataclass, field
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import pytest
import retrieval as rt


@dataclass
class H:
    chunk: dict
    score: float
    coverage: float = 1.0
    matched: list = field(default_factory=list)


def real_hits():
    """Classement RÉEL affiché par `rag.py --k 8 --debug` (textes tronqués à 350 caractères comme à l'écran)."""
    rows = [
        ("S4-u06-p114-04", 12.3, "Given a particular truth table, it should be possible for you to know which logic gate or combination of logic gates produced it. An increase in the number of logic gates also expands the truth table."),
        ("S4-u06-p121-01", 11.3, "3. Assuming that a NOT gate has an input 0, what will be its output? 4. Draw a NOT gate. Draw its truth table. 5. Assuming that an OR gate has one input at 1 and the other one at 0."),
        ("S4-u06-p117-01", 10.7, "2. Move to the inputs C and D. Remember again that for an AND gate both inputs need to be 1 in order for the output F to be 1 ... Therefore, the truth table for"),
        ("S4-u06-p116-02", 10.6, "How to work out the solution: 1. Start by looking at the inputs A and B. INPUTS OUTPUT OF OR OUTPUT OFAND OUTPUT OF NAND Table 6.2: Truth table for Figure 6.7"),
        ("S4-u06-p114-03", 10.4, "6.3 Truth tables Atruth table is a mathematical table used in boolean algebra or propositional logic to compute the outcome of all possible combinations of input values"),
        ("S4-u06-p124-01", 10.1, "We can check using truth tables whether the complex form of the expression is equivalent to the simplified form. The truth table IRU the complex form of the equation is given below"),
        ("S4-u06-p115-01", 10.1, "Truth tables for various logic gates ... We accomplish this by constructing truth tables.Atruth table arranges all possible input combinations and their relevant outputs"),
        ("S4-u06-p117-02", 10.0, "A B Q 0 0 1 0 1 0 1 0 0 1 1 0 Table 6.3: Truth tables Solutions (a) Looking at the truth table, the gate has two inputs."),
    ]
    return [H({"id": i, "text": t, "printed_page": int(i.split("-p")[1][:3])}, s) for i, s, t in rows]


@pytest.mark.parametrize("q,term", [
    ("What is a truth table?", "truth table"), ("what are logic gates", "logic gate" + "s"),
    ("Define an algorithm.", "algorithm"), ("definition of RAM", "ram"),
    ("How do I convert binary to decimal?", None), ("What is the difference between AND and OR gates in a circuit?", None)])
def test_definition_term(q, term):
    assert rt.definition_term(q) == term


def test_real_ranking_definition_chunks_rise():
    hits = real_hits()
    assert [h.chunk["id"] for h in hits].index("S4-u06-p114-03") == 4  # rang 5 avant
    after = [h.chunk["id"] for h in rt.rerank_definitions("What is a truth table?", hits)]
    assert after[0] == "S4-u06-p114-03"                   # la définition de la p.114 passe du rang 5 au rang 1
    assert after.index("S4-u06-p115-01") < 6              # celle de la p.115 passe du rang 7 à un rang retenu avec k=6


def test_non_definition_question_is_untouched():
    hits = real_hits()
    assert [h.chunk["id"] for h in rt.rerank_definitions("How do I draw a truth table?", hits)] == [h.chunk["id"] for h in hits]


def test_unrelated_term_gets_no_boost():
    hits = real_hits()
    assert [h.score for h in rt.rerank_definitions("What is a firewall?", hits)] == [h.score for h in hits]


def test_original_hits_not_mutated():
    hits = real_hits(); before = [h.score for h in hits]
    rt.rerank_definitions("What is a truth table?", hits)
    assert [h.score for h in hits] == before


def test_plural_question_finds_singular_definition():
    hit = H({"id": "x", "text": "A logic gate is an electronic device.", "printed_page": 1}, 5.0)
    other = H({"id": "y", "text": "Draw the logic gates in the circuit.", "printed_page": 2}, 6.0)
    assert [h.chunk["id"] for h in rt.rerank_definitions("What are logic gates?", [other, hit])][0] == "x"
