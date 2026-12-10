"""Reference labels (checks, directions) and human verification (sampling, answers, agreement)."""

import json
from collections import Counter

import pytest

from ecis.eval import reference_labels as R
from ecis.eval import verification as V

TEXT = ("Outlook\n"
        "Outlook for the fourth quarter of fiscal 2027 is as follows:\n"
        "•Revenue is expected to be $130.0 billion, plus or minus 3%.\n"
        "•GAAP and non-GAAP operating expenses are expected to be approximately $11.0 billion and $10.7 billion, respectively.\n"
        "Revenue for the third quarter was $115.8 billion, up 12%.\n"
        "Raises FY27 revenue guidance by $200M.")


class TestReferenceChecks:
    def test_accepts_verbatim_quote_and_plus_minus_values(self):
        item, problems = R.check_item({"quote": "Revenue is expected to be $130.0 billion", "kind": "level", "metric": "revenue",
                                       "basis": "unspecified", "period": "Q4-FY2027", "low": 126.1, "high": 133.9,
                                       "unit": "USD billion", "plus_minus": "3%"}, TEXT)
        assert problems == []
        assert item["quote"] == "•Revenue is expected to be $130.0 billion, plus or minus 3%."   # widened to the full unit
        assert TEXT[item["quote_start"]:item["quote_end"]] == item["quote"]

    def test_rejects_paraphrase_wrong_numbers_and_bad_fields(self):
        _, p = R.check_item({"quote": "Revenue should reach about $130 billion", "metric": "revenue", "basis": "unspecified",
                             "period": "Q4-FY2027", "low": 130, "high": 130, "unit": "USD billion"}, TEXT)
        assert "quote_not_verbatim" in p
        _, p = R.check_item({"quote": "Revenue is expected to be $130.0 billion", "metric": "revenue", "basis": "unspecified",
                             "period": "Q4 FY27", "low": 125, "high": 135, "unit": "dollars"}, TEXT)
        assert {"value_not_in_quote", "bad_period", "bad_unit"} <= set(p)

    def test_respectively_values_each_accepted(self):
        for basis, v in (("gaap", 11.0), ("non_gaap", 10.7)):
            _, p = R.check_item({"quote": "GAAP and non-GAAP operating expenses are expected", "metric": "operating_expenses",
                                 "basis": basis, "period": "Q4-FY2027", "low": v, "high": v, "unit": "USD billion"}, TEXT)
            assert p == []

    def test_delta_checked_against_by_clause(self):
        _, p = R.check_item({"quote": "Raises FY27 revenue guidance by $200M.", "kind": "delta", "metric": "revenue",
                             "basis": "unspecified", "period": "FY2027", "low": 200, "high": 200, "unit": "USD million"}, TEXT)
        assert p == []
        _, p = R.check_item({"quote": "Raises FY27 revenue guidance by $200M.", "kind": "delta", "metric": "revenue",
                             "basis": "unspecified", "period": "FY2027", "low": 300, "high": 300, "unit": "USD million"}, TEXT)
        assert p == ["delta_not_in_quote"]

    def test_prompt_never_mentions_system_outputs(self):
        p = R.SYSTEM_PROMPT + R.USER_TEMPLATE
        for forbidden in ("signal", "extraction system", "Llama", "{system"):
            assert forbidden.lower() not in p.lower()


def _ref(doc_id, metric, period, low, high, unit="USD billion", basis="unspecified", stated=None, status="accepted", i=0):
    return {"record": "item", "doc_id": doc_id, "ref_id": f"{doc_id}#{i}", "status": status,
            "item": {"kind": "level", "quote": f"q {metric} {low}", "metric": metric, "basis": basis, "period": period,
                     "low": low, "high": high, "unit": unit, "stated_direction": stated, "quote_start": i * 10, "quote_end": i * 10 + 5}}


class TestDirections:
    MANIFEST = [{"doc_id": "CRM_a", "ticker": "CRM", "filing_date": "2026-05-27"},
                {"doc_id": "CRM_b", "ticker": "CRM", "filing_date": "2026-08-26"}]

    def test_raised_vs_earlier_quarter_and_initiated_or_unknown_without_prior(self):
        rows = [_ref("CRM_a", "revenue", "FY2027", 45.9, 46.2, stated="raised"),
                _ref("CRM_b", "revenue", "FY2027", 46.1, 46.4, stated="raised", i=1),
                _ref("CRM_b", "revenue", "Q3-FY2027", 11.42, 11.5, i=2),
                _ref("CRM_b", "eps", "FY2027", 10.21, 10.25, unit="USD", basis="gaap", stated="raised", i=3)]
        R.add_directions(rows, self.MANIFEST)
        assert rows[1]["direction"] == "raised" and rows[1]["midpoint_delta"] == pytest.approx(0.2)
        assert rows[0]["direction"] == "unknown"     # says "raises" but the earlier value is not in the set
        assert rows[2]["direction"] == "initiated"
        assert rows[3]["direction"] == "unknown"


class TestSampling:
    @pytest.fixture()
    def paths(self, tmp_path, monkeypatch):
        monkeypatch.setattr(V, "SAMPLE_PATH", tmp_path / "sample.jsonl")
        monkeypatch.setattr(V, "ANSWERS_PATH", tmp_path / "answers.jsonl")
        manifest = [{"doc_id": f"{t}_d{q}", "ticker": t, "split": "dev" if t in ("AAA", "BBB") else "test",
                     "filing_date": f"2026-0{q + 5}-01"} for t in ("AAA", "BBB", "CCC", "DDD") for q in (1, 2)]
        monkeypatch.setattr(V, "load_manifest", lambda: manifest)
        return manifest

    def test_stratified_by_company(self):
        items = [{"ticker": t, "i": i} for t, n in (("A", 30), ("B", 2), ("C", 5)) for i in range(n)]
        picked = V.stratified_by_company(items, 9, seed=1)
        c = Counter(x["ticker"] for x in picked)
        assert c["B"] == 2 and c["A"] >= 3 and c["C"] >= 3 and len(picked) == 9
        assert V.stratified_by_company(items, 9, seed=1) == picked   # deterministic

    def test_sample_negatives_exclude_labelled_sentences(self, paths):
        text = "\n".join(f"Line {i}: revenue of ${i}.0 billion." for i in range(20))
        units = [(text.index(f"Line {i}:"), text.index(f"Line {i}:") + len(f"Line {i}: revenue of ${i}.0 billion.")) for i in range(20)]
        reference = []
        for m in paths:
            for k in range(3):
                a, b = units[k]
                r = _ref(m["doc_id"], "revenue", "FY2027", float(k), float(k), i=k)
                r["item"]["quote_start"], r["item"]["quote_end"] = a, b
                reference.append(r)
        sample = V.build_sample(n_labels=8, negatives_per_doc=5, seed=3, reference=reference,
                                doc_texts={m["doc_id"]: text for m in paths})
        labels = [s for s in sample if s["type"] == "label"]
        negs = [s for s in sample if s["type"] == "negative"]
        assert len(labels) == 8 and Counter(s["ticker"] for s in labels) == Counter({"AAA": 2, "BBB": 2, "CCC": 2, "DDD": 2})
        for n in negs:
            assert not any(units[k][0] < n["end"] and n["start"] < units[k][1] for k in range(3))
        assert all(c == 5 for c in Counter(n["doc_id"] for n in negs).values())
        assert V.load_sample() == sample

    def test_answers_and_summary(self, paths):
        sample = [{"sample_id": f"L{i}", "type": "label", "split": "dev" if i < 4 else "test", "doc_id": "x", "ticker": "AAA"} for i in range(6)]
        sample += [{"sample_id": f"N{i}", "type": "negative", "split": "dev", "doc_id": "x", "ticker": "AAA"} for i in range(4)]
        yes = {"future": "yes", "numbers": "yes", "period": "yes"}
        for i, ans in enumerate([yes, yes, yes, {**yes, "period": "no"}, {**yes, "numbers": "unsure"}, yes]):
            V.record_answer(f"L{i}", ans, 10 + i, "ap")
        V.record_answer("L3", yes, 5, "ap")            # re-answer overrides
        for i, v in enumerate(["no", "no", "yes", "unsure"]):
            V.record_answer(f"N{i}", {"is_guidance": v}, 3, "ap")
        out = V.summarize(sample, reference=[])
        assert out["labels_answered"] == 6
        assert out["label_correct"]["correct"] == 5 and out["label_correct"]["decided"] == 5
        assert out["label_correct"]["with_any_unsure"] == 1
        assert out["per_question"]["numbers"] == {"yes": 5, "no": 0, "unsure": 1, "agreement": 1.0, "ci95": V.wilson(5, 5)}
        assert out["missed_rate"]["misses"] == 1 and out["negatives"]["no"] == 2 and out["negatives"]["unsure"] == 1
        assert out["unsure"]["ids"] == ["L4", "N3"]
        assert out["seconds_per_item"]["median"] is not None
        with pytest.raises(ValueError):
            V.record_answer("L0", {"future": "maybe"}, 1, "ap")

    def test_wilson(self):
        lo, hi = V.wilson(72, 80)
        assert 0.81 < lo < 0.84 and 0.94 < hi < 0.96


def test_verify_mode_runs_and_records_time(tmp_path, monkeypatch):
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    from ecis.eval import labels as L

    manifest = L.load_manifest()
    if not manifest:
        pytest.skip("no gold manifest")
    doc = manifest[0]
    text = R._doc_text(doc)
    quote_unit = next(l for l in text.split("\n") if "$" in l or "%" in l)
    start = text.index(quote_unit)
    sample = [{"sample_id": "L000", "type": "label", "doc_id": doc["doc_id"], "ref_id": "x#0", "ticker": doc["ticker"],
               "split": doc["split"], "item": {"kind": "level", "quote": quote_unit, "metric": "revenue", "basis": "unspecified",
                                               "period": "FY2027", "low": 1.0, "high": 2.0, "unit": "USD billion",
                                               "quote_start": start, "quote_end": start + len(quote_unit)}},
              {"sample_id": "N001", "type": "negative", "doc_id": doc["doc_id"], "ticker": doc["ticker"], "split": doc["split"],
               "sentence": quote_unit, "start": start, "end": start + len(quote_unit)}]
    sp, ap = tmp_path / "s.jsonl", tmp_path / "a.jsonl"
    sp.write_text("".join(json.dumps(s) + "\n" for s in sample))
    monkeypatch.setattr(V, "SAMPLE_PATH", sp)
    monkeypatch.setattr(V, "ANSWERS_PATH", ap)
    real = Path(V.__file__).resolve().parents[3] / "data" / "gold" / "verification.jsonl"
    existed = real.exists()
    at = AppTest.from_file(str(Path(L.__file__).parent / "label_app.py"), default_timeout=120)
    at.run()
    assert not at.exception
    at.sidebar.text_input(key="verifier").set_value("ap").run()
    for r in at.radio:
        if r.key and r.key.startswith("q"):
            r.set_value("yes")
    at.run()
    next(b for b in at.button if b.label == "Save and next").click().run()
    events = [json.loads(l) for l in ap.read_text().splitlines()]
    assert events[0]["sample_id"] == "L000" and events[0]["answers"] == {"future": "yes", "numbers": "yes", "period": "yes"}
    assert events[0]["seconds"] >= 0 and events[0]["verifier"] == "ap"
    assert real.exists() == existed            # the real answers file was not touched


class TestRefV2:
    def test_prompt_v2_rules(self):
        p = R.PROMPTS["ref-v2"]
        assert 'Never join pieces of text with "..."' in p and "table ROW only" in p and '"context"' in p
        assert "updated" in p and "narrowed" in p and "revised" in p
        assert R.PROMPTS["ref-v1"] != p and R.PROMPT_VERSION == "ref-v2"

    def test_basis_from_text_not_model(self):
        row = "Revenue growth (2) | Full Year FY27 Guidance | Non-GAAP (1): Approximately 10% - 11% CC"
        item, p = R.check_item({"quote": row, "metric": "revenue_growth", "basis": "gaap", "period": "FY2027",
                                "low": 10, "high": 11, "unit": "%"}, row)
        assert p == [] and item["basis"] == "non_gaap" and item["basis_model"] == "gaap"

    def test_respectively_basis_per_value(self):
        for v, expected in ((11.0, "gaap"), (10.7, "non_gaap")):
            item, _ = R.check_item({"quote": "GAAP and non-GAAP operating expenses are expected", "metric": "operating_expenses",
                                    "basis": "unspecified", "period": "Q4-FY2027", "low": v, "high": v, "unit": "USD billion"}, TEXT)
            assert item["basis"] == expected

    def test_context_supplies_basis_when_row_has_none(self):
        text = "Non-GAAP Outlook\nRevenue: $10.0 - $10.5 billion"
        item, p = R.check_item({"quote": "Revenue: $10.0 - $10.5 billion", "context": "Non-GAAP Outlook", "metric": "revenue",
                                "basis": "gaap", "period": "FY2027", "low": 10.0, "high": 10.5, "unit": "USD billion"}, text)
        assert p == [] and item["basis"] == "non_gaap" and item["context_verbatim"] is True
        item, _ = R.check_item({"quote": "Revenue: $10.0 - $10.5 billion", "context": "an invented header", "metric": "revenue",
                                "basis": "gaap", "period": "FY2027", "low": 10.0, "high": 10.5, "unit": "USD billion"}, text)
        assert item["context_verbatim"] is False and item["basis"] == "unspecified"

    def test_stitched_quote_rejected(self):
        text = "Based on performance, the company now expects:\nAdjusted EPS: $8.00 - $8.20"
        _, p = R.check_item({"quote": "the company now expects: ... Adjusted EPS: $8.00 - $8.20", "metric": "eps",
                             "basis": "non_gaap", "period": "FY2026", "low": 8.0, "high": 8.2, "unit": "USD"}, text)
        assert "quote_not_verbatim" in p
        item, p = R.check_item({"quote": "Adjusted EPS: $8.00 - $8.20", "context": "the company now expects:", "metric": "eps",
                                "basis": "unspecified", "period": "FY2026", "low": 8.0, "high": 8.2, "unit": "USD"}, text)
        # Same rule as the pipeline: only the words GAAP / non-GAAP set the basis, so "Adjusted EPS" is
        # unspecified (the labelling guide's "adjusted → non-GAAP" rule is not applied in code; see guide §8).
        assert p == [] and item["basis"] == "unspecified"

    @pytest.mark.parametrize("word", ["updated", "narrowed", "revised", "raised", "maintained"])
    def test_new_wording_accepted(self, word):
        _, p = R.check_item({"quote": "Revenue is expected to be $130.0 billion", "metric": "revenue", "basis": "unspecified",
                             "period": "Q4-FY2027", "low": 126.1, "high": 133.9, "unit": "USD billion", "stated_direction": word}, TEXT)
        assert p == []

    def test_unknown_wording_rejected(self):
        _, p = R.check_item({"quote": "Revenue is expected to be $130.0 billion", "metric": "revenue", "basis": "unspecified",
                             "period": "Q4-FY2027", "low": 126.1, "high": 133.9, "unit": "USD billion", "stated_direction": "boosted"}, TEXT)
        assert p == ["bad_stated_wording"]

    def test_docs_to_rerun_and_recheck_keep_prompt_version(self):
        rows = [{"record": "item", "doc_id": "A", "status": "rejected", "problems": ["quote_not_verbatim"], "item": {}},
                {"record": "item", "doc_id": "A", "status": "accepted", "problems": [], "item": {}},
                {"record": "item", "doc_id": "B", "status": "rejected", "problems": ["bad_unit"], "item": {}},
                {"record": "item", "doc_id": "B", "status": "accepted", "problems": [], "item": {}},
                {"record": "item", "doc_id": "B", "status": "accepted", "problems": [], "item": {}}]
        assert R.docs_to_rerun(rows, 0.30) == ["A", "B"] and R.docs_to_rerun(rows, 0.40) == ["A"]
        v1 = {"record": "item", "doc_id": "C", "prompt_version": "ref-v1", "status": "rejected", "problems": ["bad_stated_wording"],
              "item": {"quote": "GAAP gross margin | Q4: 71.0%", "low": 71.0, "high": 71.0, "basis": "unspecified",
                       "stated_direction": "updated"}}
        R.recheck([v1])
        assert v1["status"] == "accepted" and v1["prompt_version"] == "ref-v1" and v1["item"]["basis"] == "gaap"


def test_select_best_version_per_document(monkeypatch):
    monkeypatch.setattr(R, "load_manifest", lambda: [{"doc_id": d, "ticker": "X", "filing_date": "2026-01-01"} for d in "ABC"])

    def rows(doc, version, n_ok, n_bad):
        out = [{"record": "document", "doc_id": doc, "prompt_version": version}]
        for i in range(n_ok):
            out.append({"record": "item", "doc_id": doc, "prompt_version": version, "status": "accepted", "problems": [],
                        "ref_id": f"{doc}{version}{i}", "item": {"kind": "level", "quote": f"Rev: {i}.5%", "low": i + .5, "high": i + .5,
                                                               "basis": "unspecified", "metric": "revenue", "period": "FY2027", "unit": "%"}})
        for i in range(n_bad):
            out.append({"record": "item", "doc_id": doc, "prompt_version": version, "status": "rejected",
                        "problems": ["quote_not_verbatim"], "ref_id": f"{doc}{version}x{i}", "item": {}})
        return out

    current = rows("A", "ref-v2", 0, 3) + rows("B", "ref-v2", 4, 0) + rows("C", "ref-v1", 2, 0)
    alternative = rows("A", "ref-v1", 2, 1) + rows("B", "ref-v1", 4, 0) + rows("C", "ref-v1", 9, 0)
    out, dec = R.select_best_version(current, alternative, ["A", "B"])
    assert dec["A"]["kept"] == "ref-v1" and dec["B"]["kept"] == "ref-v2"      # A: 2 > 0; B: tie keeps current
    assert {r["prompt_version"] for r in out if r["doc_id"] == "A"} == {"ref-v1"}
    assert sum(1 for r in out if r["doc_id"] == "C" and r.get("status") == "accepted") == 2   # untouched document
    doc_a = next(r for r in out if r["doc_id"] == "A" and r["record"] == "document")
    assert doc_a["version_selection"]["accepted_alternative"] == 2 and doc_a["version_selection"]["accepted_current"] == 0


def test_next_unanswered_skips_answered_and_wraps():
    ids = ["L0", "L1", "L2", "N3", "N4"]
    assert V.next_unanswered(ids, set(), None) == "L0"
    assert V.next_unanswered(ids, {"L1", "L2"}, "L0") == "N3"
    assert V.next_unanswered(ids, {"L0", "N4"}, "N3") == "L1"          # wraps around
    assert V.next_unanswered(ids, set(ids), "L2") is None


def test_save_and_next_lands_on_next_unanswered(tmp_path, monkeypatch):
    """Regression: with unanswered-first ordering, Save and next used to advance a position in a
    list that reorders after each save, skipping unanswered items and landing on answered ones."""
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    from ecis.eval import labels as L

    manifest = L.load_manifest()
    if not manifest:
        pytest.skip("no gold manifest")
    doc = manifest[0]
    text = R._doc_text(doc)
    line = next(l for l in text.split("\n") if "$" in l or "%" in l)
    st0 = text.index(line)
    sample = [{"sample_id": f"N{i}", "type": "negative", "doc_id": doc["doc_id"], "ticker": doc["ticker"],
               "split": doc["split"], "sentence": line, "start": st0, "end": st0 + len(line)} for i in range(6)]
    sp, ap = tmp_path / "s.jsonl", tmp_path / "a.jsonl"
    sp.write_text("".join(json.dumps(s) + "\n" for s in sample))
    monkeypatch.setattr(V, "SAMPLE_PATH", sp)
    monkeypatch.setattr(V, "ANSWERS_PATH", ap)
    for done in ("N1", "N2", "N4"):                      # answered earlier, out of order
        V.record_answer(done, {"is_guidance": "no"}, 1, "ap")

    at = AppTest.from_file(str(Path(L.__file__).parent / "label_app.py"), default_timeout=120)
    at.run()
    at.sidebar.text_input(key="verifier").set_value("ap").run()
    visited = []
    for _ in range(3):
        current = at.session_state["v_sid"]
        visited.append(current)
        next(r for r in at.radio if r.key == f"qn_{current}").set_value("yes")
        at.run()
        next(b for b in at.button if b.label == "Save and next").click().run()
        assert not at.exception
    assert visited == ["N0", "N3", "N5"]                 # every unanswered item, none answered twice
    answered = [json.loads(l)["sample_id"] for l in ap.read_text().splitlines()]
    assert answered == ["N1", "N2", "N4", "N0", "N3", "N5"]


def test_guidance_negatives_split_into_duplicates_and_misses():
    manifest = {"CSCO_pr": {"doc_id": "CSCO_pr", "ticker": "CSCO", "filing_date": "2026-11-12"},
                "NVDA_pr": {"doc_id": "NVDA_pr", "ticker": "NVDA", "filing_date": "2026-11-17"},
                "NVDA_cfo": {"doc_id": "NVDA_cfo", "ticker": "NVDA", "filing_date": "2026-11-17"},
                "JNJ_q2": {"doc_id": "JNJ_q2", "ticker": "JNJ", "filing_date": "2026-07-15"},
                "AEP_q3": {"doc_id": "AEP_q3", "ticker": "AEP", "filing_date": "2026-10-28"}}

    def ref(doc, metric, low, high, i=0):
        return {"record": "item", "status": "accepted", "doc_id": doc, "ref_id": f"{doc}#{i}",
                "item": {"metric": metric, "period": "FY2027", "low": low, "high": high}}

    reference = [ref("CSCO_pr", "eps", 4.38, 4.44), ref("NVDA_cfo", "revenue", 126.1, 133.9),
                 ref("JNJ_q2", "eps", 11.50, 11.65), ref("AEP_q3", "eps", 6.75, 7.05)]
    cases = {
        "table row vs sentence": ("CSCO_pr", "GAAP | Earnings per Share (1): $4.38 - $4.44", "duplicate"),
        "press release vs CFO commentary": ("NVDA_pr", "Revenue is expected to be $130.0 billion, plus or minus 3%.", "duplicate"),
        "midpoint restated": ("JNJ_q2", "The adjusted operational EPS is increasing by $0.18 to $11.58 or 7.3% at the midpoint", "duplicate"),
        "new item": ("AEP_q3", "the company plans to invest approximately $37 billion in transmission assets", "miss"),
        "same numbers, other metric": ("CSCO_pr", "Revenue: $4.38 - $4.44 billion", "miss"),
    }
    for name, (doc, sentence, expected) in cases.items():
        got = V.classify_guidance_negative({"doc_id": doc, "sentence": sentence}, reference, manifest)
        assert got["class"] == expected, name
    got = V.classify_guidance_negative({"doc_id": "NVDA_pr", "sentence": cases["press release vs CFO commentary"][1]},
                                       reference, manifest)
    assert got["of"] == "NVDA_cfo#0" and got["same_document"] is False
