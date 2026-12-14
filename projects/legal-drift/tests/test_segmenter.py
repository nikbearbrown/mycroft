from legal_drift.loader import normalize
from legal_drift.segmenter import segment


def test_numbered_sections_and_preamble():
    text = normalize(
        "SERVICES AGREEMENT\n\nIntro paragraph.\n\n"
        "1. Definitions\nTerms mean things.\n\n"
        "2. Fees\nPay on time.\n"
        "2.1 Late Fees. Interest accrues at 1% per month.\n"
    )
    clauses = segment(text)
    assert [c.key for c in clauses] == ["preamble", "1", "2", "2.1"]
    assert clauses[0].text == "SERVICES AGREEMENT Intro paragraph."
    assert clauses[1].heading == "Definitions"
    assert clauses[1].text == "Terms mean things."
    # Inline heading split off from the body.
    assert clauses[3].heading == "Late Fees"
    assert clauses[3].text == "Interest accrues at 1% per month."
    assert [c.position for c in clauses] == [0, 1, 2, 3]


def test_long_numbered_line_is_body_not_heading():
    clauses = segment("1. The Customer shall pay all fees within thirty days of the invoice date.\n")
    assert clauses[0].number == "1"
    assert clauses[0].heading is None
    assert clauses[0].text.startswith("The Customer shall pay")


def test_markdown_and_keyword_headings():
    text = normalize(
        "# Privacy Policy\n\n## 1. Data We Collect\nEmail and name.\n\n"
        "## Your Rights\nYou may opt out.\n\n"
        "Section 4: Contact\nWrite to us.\n"
    )
    clauses = segment(text)
    assert [(c.key, c.heading) for c in clauses] == [
        ("privacy policy", "Privacy Policy"),
        ("1", "Data We Collect"),
        ("your rights", "Your Rights"),
        ("4", "Contact"),
    ]


def test_bare_number_is_not_a_heading():
    clauses = segment("Preface.\n2026 was a busy year for the parties.\n\nMore text.\n")
    # No headings at all -> paragraph fallback.
    assert [c.key for c in clauses] == ["p1", "p2"]


def test_paragraph_fallback():
    clauses = segment(normalize("First paragraph\nwraps here.\n\n\n\nSecond paragraph.\n"))
    assert [c.text for c in clauses] == ["First paragraph wraps here.", "Second paragraph."]


def test_duplicate_keys_are_made_unique():
    clauses = segment("## Notes\nA.\n\n## Notes\nB.\n")
    assert [c.key for c in clauses] == ["notes", "notes#2"]


def test_normalize_unifies_cosmetic_differences():
    assert normalize("a\r\nb c “q”  \n\n\n\nd") == 'a\nb c "q"\n\nd\n'
