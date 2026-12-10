"""Configuration des manuels du corpus (unites, pagination, glossaire).

Les debuts d'unite viennent des tables des matieres des PDF REB. Ils sont verifies
automatiquement par extract.py (le titre doit apparaitre sur la page de debut).
"""

MANUALS = {
    "Computer_Science_S4_SB": {
        "subject": "Computer Science",
        "level": "S4",
        "offset": 11,            # valeur de repli ; detect_offset() la confirme
        "units": [
            (1, "Computer Fundamentals", 1),
            (2, "Computer Architecture & Assembly", 16),
            (3, "Safe & Ethical Use of Computers", 54),
            (4, "Computer Software Installation", 62),
            (5, "Number Systems", 85),
            (6, "Boolean Algebra and Logic Gates", 111),
            (7, "Introduction to Computer Algorithm", 132),
            (8, "Control Structures and One Dimension Array", 148),
            (9, "Introduction to Computer Programming", 171),
            (10, "Introduction to C++ Programming", 182),
            (11, "Operators and Expressions in C++", 202),
            (12, "Control Statements in C++", 220),
            (13, "Functions in C++ Programming", 243),
            (14, "Arrays in C++ Programming", 262),
            (15, "Introduction to Operating Systems", 277),
            (16, "HTML-Based Web Development", 303),
            (17, "Cascading Style Sheet", 344),
        ],
        "glossary_start": 387,
        "index_start": None,
        "tutor_units": list(range(1, 11)),   # les 10 chapitres retenus pour les tests et la demo
    },
    "ICT_S2_SB": {
        "subject": "ICT",
        "level": "S2",
        "offset": 10,
        "units": [
            (1, "Data Protection", 1),
            (2, "ICT in Financial Transactions", 23),
            (3, "Objects in a Document", 43),
            (4, "Spreadsheet Basics", 94),
            (5, "Worksheet Data Presentation", 128),
            (6, "ArcGIS", 149),
            (7, "Complex Formulae and Functions", 185),
            (8, "Network Components and Social Media Applications", 229),
            (9, "Game Programming (Scratch)", 256),
        ],
        "glossary_start": 294,
        "index_start": 304,
        "tutor_units": list(range(1, 10)),
    },
}


def manual_for(pdf_path: str) -> tuple:
    """Retourne (cle, config) a partir du nom de fichier ; tolere espaces et underscores."""
    import os
    stem = os.path.splitext(os.path.basename(pdf_path))[0]
    key = stem.replace(" ", "_")
    if key in MANUALS:
        return key, MANUALS[key]
    raise KeyError(f"Manuel inconnu : {stem!r}. Ajoute-le dans ingestion/manuals.py")
