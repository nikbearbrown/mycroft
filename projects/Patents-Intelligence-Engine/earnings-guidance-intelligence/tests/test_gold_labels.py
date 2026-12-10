"""Gold-label store: append-only events, resume, validation, highlighting; no system output."""

import json
from pathlib import Path

from ecis.eval import labels as L

DOC = "Outlook\nRevenue is expected to be $130.0 billion, plus or minus 3%.\nGross margin is expected to be 71.0% - 72.0%."
ITEM = {"kind": "level", "quote": "Revenue is expected to be $130.0 billion, plus or minus 3%.", "metric": "revenue",
        "basis": "unspecified", "period": "Q4-FY2027", "low": 126.1, "high": 133.9, "unit": "USD billion",
        "plus_minus": "3%", "direction": "initiated", "stated_direction": None, "notes": None}


def test_add_delete_status_and_resume(tmp_path):
    path = tmp_path / "labels.jsonl"
    a = L.add_item("NVDA_doc", ITEM, "ap", path)
    b = L.add_item("NVDA_doc", {**ITEM, "metric": "gross_margin", "low": 71.0, "high": 72.0, "unit": "%"}, "ap", path)
    L.delete_item("NVDA_doc", a, "ap", path)
    L.set_status("NVDA_doc", "done", "ap", path)
    L.set_status("CRM_doc", "done", "ap", path)          # done with zero items (no guidance)
    state = L.load_state(path)                            # a fresh process resumes from the file
    assert list(state["NVDA_doc"].items) == [b] and state["NVDA_doc"].status == "done"
    assert state["CRM_doc"].items == {} and state["CRM_doc"].status == "done"
    events = [json.loads(l) for l in path.read_text().splitlines()]
    assert [e["event"] for e in events] == ["add", "add", "delete", "status", "status"]  # append-only
    assert all(e["doc_id"] and e["labeler"] == "ap" and e["ts"] for e in events)


def test_validation():
    assert L.validate_item(ITEM, DOC) == []
    bad = {**ITEM, "quote": "Revenue is expected to be $131 billion", "period": "Q4 FY27", "low": 5, "high": 1}
    errs = L.validate_item(bad, DOC)
    assert any("substring" in e for e in errs) and any("period" in e for e in errs) and any("low must be" in e for e in errs)


def test_highlight_marks_candidate_numbers_and_escapes_html():
    out = L.highlight_html("Revenue <b> $130.0 billion, plus or minus 3% and 50 basis points")
    assert "&lt;b&gt;" in out
    for frag in ("$130.0 billion", "plus or minus", "3%", "50 basis points"):
        assert f"<mark>{frag}</mark>" in out


def test_label_app_never_reads_system_extractions():
    src = (Path(L.__file__).parent / "label_app.py").read_text() + Path(L.__file__).read_text()
    for forbidden in ("signals.db", "get_connection", "signals_from_items", "read_chunk", "llm_reader", "SELECT"):
        assert forbidden not in src, forbidden


def test_default_path_is_resolved_at_call_time(tmp_path, monkeypatch):
    """Regression: the store must honour a redirected LABELS_PATH (never write the real file in tests)."""
    target = tmp_path / "labels.jsonl"
    monkeypatch.setattr(L, "LABELS_PATH", target)
    L.add_item("X_doc", ITEM, "t")
    assert target.exists() and "X_doc" in L.load_state()
