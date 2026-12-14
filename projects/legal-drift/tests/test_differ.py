from legal_drift.differ import diff_clauses, inline_diff
from legal_drift.loader import load_document
from legal_drift.models import ChangeType
from legal_drift.segmenter import segment


def _diff(old: str, new: str):
    return diff_clauses(segment(old), segment(new))


def test_identical_documents_have_no_changes():
    doc = "1. Fees\nPay in 30 days.\n\n2. Term\nTwo years.\n"
    assert _diff(doc, doc) == []


def test_modified_clause_has_inline_diff():
    changes = _diff("1. Fees\nPay in 30 days.\n", "1. Fees\nPay in 15 days.\n")
    assert len(changes) == 1
    c = changes[0]
    assert c.change_type is ChangeType.MODIFIED
    assert c.old_section == c.new_section == "1 Fees"
    assert "[-30-] {+15+}" in c.inline_diff
    assert 0 < c.similarity < 1


def test_added_and_removed():
    old = "1. Fees\nPay in 30 days.\n\n2. Non-Solicitation\nNo poaching staff for a year.\n"
    new = "1. Fees\nPay in 30 days.\n\n2. Audit\nCustomer may audit Provider records annually.\n"
    changes = _diff(old, new)
    assert [(c.change_type, c.old_section, c.new_section) for c in changes] == [
        (ChangeType.REMOVED, "2 Non-Solicitation", None),
        (ChangeType.ADDED, None, "2 Audit"),
    ]


def test_insertion_renumbering_is_not_reported():
    old = "1. Fees\nPay in 30 days.\n\n2. Term\nTwo years.\n\n3. Law\nNew York law applies.\n"
    new = (
        "1. Fees\nPay in 30 days.\n\n2. Audit\nCustomer may audit records.\n\n"
        "3. Term\nTwo years.\n\n4. Law\nNew York law applies.\n"
    )
    changes = _diff(old, new)
    assert len(changes) == 1
    assert changes[0].change_type is ChangeType.ADDED
    assert changes[0].new_section == "2 Audit"


def test_modified_clause_found_after_renumbering():
    old = "1. Fees\nPay in 30 days.\n\n2. Law\nThis Agreement is governed by New York law.\n"
    new = (
        "1. Fees\nPay in 30 days.\n\n2. Audit\nCustomer may audit records.\n\n"
        "3. Law\nThis Agreement is governed by Delaware law.\n"
    )
    changes = {c.change_type: c for c in _diff(old, new)}
    assert set(changes) == {ChangeType.ADDED, ChangeType.MODIFIED}
    assert changes[ChangeType.MODIFIED].old_section == "2 Law"
    assert changes[ChangeType.MODIFIED].new_section == "3 Law"


def test_reordered_clause_is_moved():
    old = "1. A\nAlpha text here.\n\n2. B\nBravo text here.\n\n3. C\nCharlie text here.\n"
    new = "1. C\nCharlie text here.\n\n2. A\nAlpha text here.\n\n3. B\nBravo text here.\n"
    changes = _diff(old, new)
    assert len(changes) == 1
    assert changes[0].change_type is ChangeType.MOVED
    assert (changes[0].old_section, changes[0].new_section) == ("3 C", "1 C")


def test_changes_are_in_document_order_with_sequential_ids(examples):
    old = segment(load_document(examples / "msa_v1.txt"))
    new = segment(load_document(examples / "msa_v2.txt"))
    changes = diff_clauses(old, new)
    assert [c.change_id for c in changes] == [f"c-{i:03d}" for i in range(1, len(changes) + 1)]
    summary = [(c.change_type.value, c.new_section or c.old_section) for c in changes]
    assert summary == [
        ("modified", "1 Definitions"),
        ("modified", "2 Services"),
        ("modified", "3 Fees and Payment"),
        ("moved", "4 Force Majeure"),
        ("modified", "5.2 Termination for Convenience"),
        ("added", "6 Data Processing"),
        ("modified", "10.1 Cap"),
        ("removed", "10 Non-Solicitation"),
        ("modified", "12 Governing Law"),
        ("modified", "13 Notices"),
    ]


def test_inline_diff_format():
    assert inline_diff("a b c", "a x c d") == "a [-b-] {+x+} c {+d+}"
