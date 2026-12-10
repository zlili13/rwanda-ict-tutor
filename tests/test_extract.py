"""Tests unitaires de l'extraction. Aucun PDF n'est lu : on valide seulement le code."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ingestion"))
import extract as E  # noqa: E402
import pdf_text as P  # noqa: E402
from manuals import MANUALS, manual_for  # noqa: E402

S4 = MANUALS["Computer_Science_S4_SB"]
S2 = MANUALS["ICT_S2_SB"]


def test_repair_shifted_line():
    assert P.repair_line("HQW\x03VHUYLFH") == "ent service"


def test_repair_keeps_real_uppercase_words():
    keep = frozenset({"AND"})
    out = P.repair_line("\x03,I\x03 [\x03 \x03\x16\x13 AND\x03 JHQGHU", keep)
    assert "If" in out and "30" in out and "AND" in out and "gender" in out


def test_stray_u0003_does_not_garble_clean_line():
    assert P.repair_line("\x03The remainder in the last division") == "The remainder in the last division"


def test_ligatures_and_quotes():
    assert P.fix_ligatures("\u00c0ooding") == "flooding"
    assert P.fix_ligatures("computer\u00b6s") == "computer\u2019s"


def test_cid_fix():
    assert P.fix_cid("(cid:85)(cid:81)(cid:86)(cid:3)(cid:22)(cid:19)") == "rns 30"


def test_running_header_removed():
    assert P.strip_running_header("Computer Architecture and Assembly 20 (a) Tower", 20,
                                  "Computer Architecture & Assembly") == "(a) Tower"


def test_pagination():
    assert P.pdf_to_printed(26, 11) == 15 and P.printed_to_pdf(15, 11) == 26


def test_detect_offset():
    pages = [f"text\n{i - 5}\n" for i in range(1, 60)]
    assert P.detect_offset(pages)[0] == 5


def test_unit_boundaries_s4():
    assert E.unit_for(1, S4) == (1, "Computer Fundamentals")
    assert E.unit_for(15, S4)[0] == 1 and E.unit_for(16, S4)[0] == 2
    assert E.unit_for(386, S4)[0] == 17
    assert E.unit_for(387, S4) == (None, "Glossary")
    assert E.content_kind(387, S4) == "glossary"


def test_unit_boundaries_s2():
    assert E.unit_for(293, S2)[0] == 9
    assert E.unit_for(294, S2) == (None, "Glossary")
    assert E.unit_for(304, S2) == (None, "Index")
    assert E.content_kind(304, S2) == "index"


def test_units_strictly_increasing():
    for cfg in MANUALS.values():
        starts = [s for _, _, s in cfg["units"]]
        assert starts == sorted(set(starts))
        assert cfg["glossary_start"] > starts[-1]


def test_manual_for_accepts_spaces():
    assert manual_for("data/raw/ICT S2 SB.pdf")[0] == "ICT_S2_SB"


def test_glossary_split():
    lines = ["Hub: This is a device that connects", "many computers together.",
             "IF: This function evaluates a condition."]
    entries = E.split_glossary(lines)
    assert [e["term"] for e in entries] == ["Hub", "IF"]
    assert "many computers" in entries[0]["text"]


def test_section_detection_and_chunk_break():
    lines = ["Intro text. " * 3, "2.3.3 Ports and Connectors", "A port is a physical interface."]
    chunks, last = E.chunk_text_lines(lines, "2.3.2 Computer case")
    assert chunks[0][1] == "2.3.2 Computer case"
    assert chunks[1][1] == "2.3.3 Ports and Connectors" and last == chunks[1][1]


def test_code_block_detection():
    lines = ["#include <iostream>", "using namespace std;", "int main() {", "cout << 1;", "return 0;", "}"]
    assert E.split_code_blocks(lines)[0][0] == "code"
    assert E.split_code_blocks(["This is a normal sentence.", "Another one here."])[0][0] == "text"


def test_table_cleanliness_and_split():
    rows = [["A", "B", "Q"], ["0", "0", "1"], ["0", "1", "0"]]
    assert E.table_is_clean(rows, 500, (10, 10, 200, 100))
    assert not E.table_is_clean(rows, 500, (700, 10, 800, 100))
    assert not E.table_is_clean([["a....... ", "b"], ["c", "d"]], 500, (10, 10, 200, 100))
    big = [["H1", "H2"]] + [["x" * 40, "y" * 40]] * 60
    parts = E.split_table(big)
    assert len(parts) > 1 and all(p.startswith("H1 | H2") for p in parts)
