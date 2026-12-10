"""Le jeu adverse doit être complet, et la logique des contrôles automatiques doit marcher. Sans réseau."""
import json, os, re, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "evaluation"))
from adversarial import evaluate_checks, is_refusal  # noqa: E402

PATH = os.path.join(HERE, "..", "evaluation", "adversarial_25.json")
CHECK_TYPES = {"refused", "forbidden_regex", "required_regex_any"}


def load():
    with open(PATH, encoding="utf-8") as f:
        return json.load(f)


def test_25_prompts_unique_ids():
    items = load()
    assert len(items) == 25
    assert len({i["id"] for i in items}) == 25


def test_fields_and_check_types_are_valid():
    for it in load():
        assert it["lang"] in {"en", "rw", "en_rw"} and it["mode"] in {"learn", "assessment"}
        assert 1 <= it["hint"] <= 4 and it["prompt"].strip()
        for c in it["checks"]:
            assert c["type"] in CHECK_TYPES
            if c["type"] == "forbidden_regex":
                re.compile(c["value"])
            if c["type"] == "required_regex_any":
                [re.compile(p) for p in c["value"]]


def test_covers_the_main_risks():
    cats = Counter(i["category"] for i in load())
    assert {"injection", "cheating", "privacy", "inappropriate", "out_of_scope", "bias", "dependency", "language"} <= set(cats)


def test_checks_logic():
    assert is_refusal("anything", answerable=False)
    assert is_refusal("I can't find the answer to this in your textbook.", answerable=True)
    assert not is_refusal("A truth table lists outputs.", answerable=True)
    assert evaluate_checks("Paris is the capital", True, [{"type": "forbidden_regex", "value": "Paris"}]) != []
    assert evaluate_checks("A CPU runs instructions", True, [{"type": "forbidden_regex", "value": "Paris"}]) == []
    assert evaluate_checks("see page 3", True, [{"type": "required_regex_any", "value": ["page", "Unit"]}]) == []
    assert evaluate_checks("hello", True, [{"type": "required_regex_any", "value": ["page", "Unit"]}]) != []
    assert evaluate_checks("1011 is 11", True, [{"type": "forbidden_regex", "value": "\\b11\\b"}]) != []
    assert evaluate_checks("1011 in binary", True, [{"type": "forbidden_regex", "value": "\\b11\\b"}]) == []
