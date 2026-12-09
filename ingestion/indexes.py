"""Les trois index du projet. Seul `tutor_corpus` peut alimenter les réponses du tuteur."""
INDEXES = {
    "tutor_corpus": {
        "sources": ["Computer_Science_S4_SB.pdf", "ICT_S2_SB.pdf"],
        "used_by_tutor": True,
        "purpose": "Programme scolaire REB : seule source des réponses citées.",
    },
    "benchmark_tables": {
        "sources": ["ICT_in_Education_Implementation_plan.pdf"],
        "used_by_tutor": False,
        "purpose": "Test d'extraction de tableaux à cellules fusionnées (document de politique, hors programme).",
    },
    "benchmark_ocr": {
        "sources": ["s4_scan_sample.pdf"],
        "used_by_tutor": False,
        "purpose": "Scan synthétique (250 DPI, sans bruit papier) : OCR comparé au texte natif.",
    },
}
REQUIRED_METADATA = ("subject", "level", "unit", "unit_title", "printed_page", "pdf_page",
                     "source_file", "content_type", "extraction_method")  # extraction_method: native | ocr | table


def assert_tutor_safe(index_name: str) -> None:
    """À appeler dans backend/rag.py avant toute recherche : refuse les index de benchmark."""
    if not INDEXES.get(index_name, {}).get("used_by_tutor", False):
        raise PermissionError(f"L'index '{index_name}' est réservé aux benchmarks, pas au tuteur.")
