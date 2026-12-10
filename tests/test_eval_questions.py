"""Le jeu de 30 questions doit être complet et équilibré : 3 questions par unité, de 1 à 10."""
import json, os
from collections import Counter

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "evaluation", "questions_30.json")


def load():
    with open(PATH, encoding="utf-8") as f:
        return json.load(f)


def test_thirty_questions_with_unique_ids():
    qs = load()
    assert len(qs) == 30
    assert len({q["id"] for q in qs}) == 30


def test_three_questions_per_unit():
    counts = Counter(q["unit"] for q in load())
    assert sorted(counts) == list(range(1, 11))
    assert all(c == 3 for c in counts.values())


def test_every_question_has_required_fields():
    for q in load():
        assert q["question"].strip().endswith("?") or q["question"].strip().endswith(".")
        assert q["type"] in {"definition", "concept", "comparison", "procedure", "calculation"}
        assert q["expected_keywords"]
