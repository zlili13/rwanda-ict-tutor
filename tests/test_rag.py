"""Tests du retrieval. Corpus synthetique : aucun PDF requis."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
import rag  # noqa: E402


def mk(i, text, level="S4", unit=6, page=114, ctype="text", title="Boolean Algebra and Logic Gates", sec="6.3 Truth tables"):
    return {"id": f"{level}-{i}", "subject": "Computer Science", "level": level, "unit": unit,
            "unit_title": title, "section": sec,
            "printed_page": page, "pdf_page": page + 11, "source": "x.pdf", "content_type": ctype,
            "method": "native", "tutor_eligible": True, "flags": [], "text": text}


def corpus():
    base = [mk(i, f"Unit filler paragraph number {i} about keyboards mice monitors printers scanners", unit=1, page=5, title="Computer Fundamentals", sec="1.1 Peripherals") for i in range(10)]
    base.append(mk(100, "A truth table lists all possible input combinations of a logic gate and the resulting output.", page=114))
    base.append(mk(101, "An AND gate outputs 1 only when all its inputs are 1.", page=113))
    base.append(mk(102, "A truth table lists rows for S2 spreadsheets.", level="S2", unit=4, page=99))
    return base


def test_tokenize_and_stem():
    assert rag.tokenize("What are the viruses?") == ["virus"]
    assert rag.stem("gates") == "gate" and rag.stem("class") == "class"


def test_programming_keywords_are_kept_in_context():
    assert rag.tokenize("What is an if statement used for?") == ["if", "statement"]
    assert rag.tokenize("What does an AND gate do?") == ["and", "gate"]
    assert rag.tokenize("How does a for loop work?")[:2] == ["for", "loop"]
    assert rag.tokenize("What is a do while loop?")[:2] == ["do", "while"]
    assert "for" not in rag.tokenize("What is a loop used for?")
    assert "or" not in rag.tokenize("Is it big or small?")


def test_finds_right_chunk_with_citation():
    r = rag.Retriever(corpus(), known_df=1)
    res = rag.retrieve(r, "What is a truth table?", level="S4", min_score=0)
    assert res.answerable
    top = res.hits[0]
    assert top.chunk["printed_page"] == 114 and "page 114" in top.citation()


def test_level_filter():
    r = rag.Retriever(corpus(), known_df=1)
    hits = r.search("truth table", level="S4")
    assert all(h.chunk["level"] == "S4" for h in hits)


def test_refuses_out_of_corpus():
    r = rag.Retriever(corpus(), known_df=1)
    res = rag.retrieve(r, "Who won the World Cup in 2018?", level="S4")
    assert not res.answerable and res.hits == []


def test_ineligible_and_index_not_loaded(tmp_path):
    import json
    rows = [mk(1, "eligible text here for the tutor to read"), {**mk(2, "hidden"), "tutor_eligible": False},
            {**mk(3, "index entry"), "content_type": "index"}]
    p = tmp_path / "Computer_Science_S4_SB_chunks.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in rows), encoding="utf-8")
    assert [c["id"] for c in rag.load_chunks(str(tmp_path))] == ["S4-1"]
