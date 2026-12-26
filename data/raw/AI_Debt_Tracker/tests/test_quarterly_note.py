"""The quarterly note's formatting and read-back (scripts/quarterly_note.py); no data folder needed."""
import pytest

qn = pytest.importorskip("quarterly_note")


def test_money_round_trip():
    for usd in (7_976_000_000.0, -790_000_000.0, 0.0, 995_060_000_000.0, 4_999_999.0):
        assert qn._close(qn._money(qn.bn(usd)), usd)
    assert qn.bn(-790_000_000.0) == "-$0.79 bn"
    assert qn.bn(None) == "n/a" and qn._money("n/a") is None
    assert qn._money("**$554.09 bn**") == pytest.approx(554.09)


def test_close_rejects_a_changed_number():
    assert not qn._close(qn._money("$7.89 bn"), 7_976_000_000.0)
    assert not qn._close(None, 1.0)


def test_graded_text():
    l1 = {"level": "L1", "l1": {"matched": 8, "truth": 8}, "l3": {"total_debt": {"error_pct": 12.67}}}
    assert qn.graded_text({"grade": l1, "waiting": False}) == "L1: 8 of 8 bonds found; total off by 12.7%"
    assert qn.graded_text({"grade": None, "waiting": True}) == "waiting for the report's answer data"
    l3 = {"level": "L3", "l3": {"total_debt": {"error_pct": -0.2}}}
    assert qn.graded_text({"grade": l3, "waiting": False}) == "L3: total off by 0.2%"


def test_note_name():
    assert qn.note_name("2026-09-30") == "2026-Q3" and qn.note_name("2026-12-31") == "2026-Q4"
