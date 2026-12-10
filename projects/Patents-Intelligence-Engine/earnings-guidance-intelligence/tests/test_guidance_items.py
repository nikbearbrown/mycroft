"""Guidance items: period normalisation, prior linking, midpoint math, quotes, multi-item extraction."""

from datetime import date

import pytest

from ecis.config.settings import settings
from ecis.extraction.guidance_items import (
    ItemContext,
    compute_direction,
    consensus,
    ground_item_quote,
    is_definition,
    is_heading,
    normalize_item,
    resolve_direction,
    stated_direction,
    value_backed_by,
)
from ecis.extraction.periods import FiscalCalendar, parse_period

CRM = FiscalCalendar.from_code("FYE:0131")    # FY2027 = Feb 2026 – Jan 2027
NVDA = FiscalCalendar.from_code("0125")
CAL = FiscalCalendar.from_code("1231")


# ------------------------------------------------------------------ periods (D19)

class TestPeriods:
    @pytest.mark.parametrize("text,expected", [
        ("Q3 FY27", "Q3-FY2027"),
        ("Q3 FY2027", "Q3-FY2027"),
        ("FY27 Q3", "Q3-FY2027"),
        ("third quarter of fiscal 2027", "Q3-FY2027"),
        ("fourth quarter of fiscal 2027, which includes an additional week", "Q4-FY2027"),
        ("fiscal 2027 second quarter", "Q2-FY2027"),
        ("full year FY27", "FY2027"),
        ("Full Year FY27 Guidance", "FY2027"),
        ("full-year fiscal 2027", "FY2027"),
        ("fiscal 2027", "FY2027"),
        ("FY2027", "FY2027"),
        ("second half of FY27", "H2-FY2027"),
        ("H1 FY28", "H1-FY2028"),
        ("Q4-FY2027", "Q4-FY2027"),
    ])
    def test_explicit_forms(self, text, expected):
        assert parse_period(text, CRM) == expected

    def test_dates_use_the_fiscal_calendar(self):
        assert parse_period("three months ending October 31, 2026", CRM) == "Q3-FY2027"
        assert parse_period("year ending January 31, 2027", CRM) == "FY2027"
        assert parse_period("three months ending October 31, 2026", CAL) == "Q4-FY2026"
        assert parse_period("year ending December 31, 2026", CAL) == "FY2026"

    def test_relative_forms_need_a_reference_date(self):
        # CRM filed 2026-08-26 → reports Q2 FY2027
        assert parse_period("next quarter", CRM, "2026-08-26") == "Q3-FY2027"
        assert parse_period("the fourth quarter", CRM, "2026-08-26") == "Q4-FY2027"
        assert parse_period("the second quarter", CRM, "2026-08-26") == "Q2-FY2028"
        assert parse_period("full year", CRM, "2026-08-26") == "FY2027"
        assert parse_period("next quarter", CRM) is None

    def test_q4_report_rolls_into_next_fiscal_year(self):
        # NVDA files Q4 FY2027 results in late Feb 2027
        assert NVDA.reported_quarter(date(2027, 2, 25)) == (4, 2027)
        assert parse_period("next quarter", NVDA, "2027-02-25") == "Q1-FY2028"
        assert parse_period("full year", NVDA, "2027-02-25") == "FY2028"

    @pytest.mark.parametrize("junk", ["third-party customers' revenue share", "over 20 years", "second half",
                                      "", None, "long term", "the coming years"])
    def test_rejects_unparseable(self, junk):
        assert parse_period(junk, CRM) is None

    def test_calendar_codes(self):
        assert CRM.fiscal_year(date(2026, 2, 1)) == 2027
        assert CRM.fiscal_year(date(2027, 1, 31)) == 2027
        assert CRM.fiscal_quarter(date(2026, 8, 15)) == (3, 2027)
        assert FiscalCalendar.from_code("calendar").fye_month == 12


# ------------------------------------------------------------------ midpoint math (D16 / D20)

class TestMidpointDirection:
    def test_crm_full_year_revenue_raise(self):
        """CRM FY27 revenue guidance $45.9–46.2B (May) → $46.1–46.4B (Aug)."""
        r = compute_direction(45.9, 46.2, 46.1, 46.4, "USD billion")
        assert r["direction"] == "raised"
        assert r["midpoint_delta"] == pytest.approx(0.20)          # 46.05 → 46.25
        assert r["midpoint_delta_pct"] == pytest.approx(0.4343, abs=1e-3)

    def test_lowered(self):
        r = compute_direction(10.0, 10.4, 9.8, 10.0, "USD billion")
        assert r["direction"] == "lowered" and r["midpoint_delta"] == pytest.approx(-0.3)

    def test_maintained_within_relative_tolerance(self, monkeypatch):
        monkeypatch.setattr(settings, "direction_tolerance_rel", 0.001)
        assert compute_direction(46.1, 46.4, 46.12, 46.42, "USD billion")["direction"] == "maintained"
        assert compute_direction(46.1, 46.4, 46.2, 46.5, "USD billion")["direction"] == "raised"

    def test_percent_uses_absolute_points(self, monkeypatch):
        monkeypatch.setattr(settings, "direction_tolerance_pp", 0.05)
        assert compute_direction(34.3, 34.3, 34.3, 34.3, "%")["direction"] == "maintained"
        assert compute_direction(71.0, 72.0, 71.0, 72.08, "%")["direction"] == "maintained"
        assert compute_direction(20.6, 20.6, 20.1, 20.1, "%")["direction"] == "lowered"

    def test_scales_compare_across_units(self):
        r = compute_direction(11270, 11350, 11.42, 11.5, "USD billion", prior_unit="USD million")
        assert r["direction"] == "raised" and r["midpoint_delta"] == pytest.approx(0.15)

    def test_no_prior_is_initiated(self):
        assert compute_direction(None, None, 126.1, 133.9, "USD billion")["direction"] == "initiated"


# ------------------------------------------------------------------ linking

def _item(low, high, period="FY2027", metric="revenue", unit="USD billion", basis=None, stated=None):
    return {"metric": metric, "basis": basis, "period": period, "low": low, "high": high, "unit": unit,
            "stated_direction": stated, "quote": "q", "confidence": 0.9}


class TestLinking:
    def test_links_to_most_recent_prior_and_computes_raise(self):
        rows = [
            {"signal_id": 7, "transcript_date": "2026-05-27", "value_low": 45.9, "value_high": 46.2, "value_unit": "USD billion"},
            {"signal_id": 3, "transcript_date": "2026-02-25", "value_low": 45.8, "value_high": 46.2, "value_unit": "USD billion"},
        ]
        seen = {}

        def fetch(ticker, metric, period, before):
            seen.update(ticker=ticker, metric=metric, period=period, before=before)
            return rows

        r = resolve_direction("crm", _item(46.1, 46.4, stated="raised"), "2026-08-26", fetch)
        assert seen == {"ticker": "CRM", "metric": "revenue", "period": "FY2027", "before": "2026-08-26"}
        assert r["prior_match"] == "exact"
        assert r["prior_signal_id"] == 7 and r["direction"] == "raised"
        assert r["prior_value_low"] == 45.9 and r["midpoint_delta"] == pytest.approx(0.2)
        assert r["direction_conflict"] is False

    def test_no_prior_initiated_and_stated_raise_is_flagged_not_resolved(self):
        r = resolve_direction("CRM", _item(45.9, 46.2, stated="raised"), "2026-05-27", lambda *a: [])
        assert r["direction"] == "initiated" and r["stated_direction"] == "raised"
        assert r["direction_conflict"] is True

    def test_stated_maintained_but_numbers_moved_is_flagged(self):
        rows = [{"signal_id": 1, "transcript_date": "2026-05-27", "value_low": 12.0, "value_high": 12.0, "value_unit": "%"}]
        r = resolve_direction("CRM", _item(11.5, 11.5, unit="%", stated="maintained"), "2026-08-26", lambda *a: rows)
        assert r["direction"] == "lowered" and r["direction_conflict"] is True

    def test_skips_prior_with_incomparable_unit(self):
        rows = [{"signal_id": 2, "transcript_date": "2026-05-27", "value_low": 11.0, "value_high": 12.0, "value_unit": "%"}]
        r = resolve_direction("CRM", _item(46.1, 46.4), "2026-08-26", lambda *a: rows)
        assert r["direction"] == "initiated" and r["prior_signal_id"] is None

    def test_db_linking_end_to_end(self, tmp_path, monkeypatch):
        from ecis.db.init_db import init_all
        from ecis.extraction.triangulator import log_signal, signals_from_items

        monkeypatch.setattr(settings, "db_dir", tmp_path)
        init_all()

        def chunk(text, day):
            return {"chunk_index": 0, "text": text, "ticker": "CRM", "transcript_date": day,
                    "section_label": "prepared_remarks", "speaker": "", "char_start": 0, "char_end": len(text),
                    "source_type": "edgar", "release_regions": ["outlook"]}

        may = "Raises midpoint of full year FY27 revenue guidance, now expects $45.9 billion to $46.2 billion."
        aug = "Salesforce raises full year FY27 revenue guidance to $46.1 billion to $46.4 billion."
        for text, day, lo, hi in ((may, "2026-05-27", 45.9, 46.2), (aug, "2026-08-26", 46.1, 46.4)):
            item = {**_item(lo, hi, stated="raised"), "quote": text, "quote_start": 0, "quote_end": len(text)}
            [sig] = signals_from_items(chunk(text, day), {"items": [item], "llm_model": "m"})
            log_signal(sig)
        from ecis.db.init_db import get_connection

        rows = get_connection("signals").execute(
            "SELECT direction, stated_direction, direction_conflict, prior_signal_id, midpoint_delta "
            "FROM signals ORDER BY signal_id").fetchall()
        assert [tuple(r) for r in rows] == [("initiated", "raised", 1, None, None), ("raised", "raised", 0, 1, pytest.approx(0.2))]


# ------------------------------------------------------------------ quotes (D17)

class TestQuotes:
    TEXT = ("Q4 FY2027 Outlook\n"
            "Outlook for the fourth quarter of fiscal 2027 is as follows:\n"
            "•Revenue is expected to be $130.0 billion, plus or minus 3%.\n"
            "•GAAP and non-GAAP gross margins are expected to be between 71.0% and 72.0%.\n"
            "Revenue: Q4 FY2027 Outlook $130.0 | Q3 FY2027 $115.8\n"
            "GAAP operating margin is the proportion of GAAP income from operations as a percentage of GAAP revenue.")

    def test_heading_quote_is_replaced_by_the_sentence_with_the_value(self):
        q, a, b = ground_item_quote(self.TEXT, "Q4 FY2027 Outlook", 126.1, 133.9, "revenue")
        assert q == "•Revenue is expected to be $130.0 billion, plus or minus 3%."
        assert self.TEXT[a:b] == q

    def test_partial_quote_is_widened_to_the_full_sentence(self):
        q, _, _ = ground_item_quote(self.TEXT, "gross margins are expected to be between", 71.0, 72.0)
        assert q == "•GAAP and non-GAAP gross margins are expected to be between 71.0% and 72.0%."

    def test_table_row_is_a_valid_quote(self):
        text = "Q3 FY27 Guidance\nRevenue: $11.42 to $11.50 Billion | Full Year FY27: $46.1 to $46.4 Billion"
        q, _, _ = ground_item_quote(text, "Q3 FY27 Guidance", 11.42, 11.5)
        assert q.startswith("Revenue: $11.42 to $11.50 Billion")

    def test_never_a_heading_or_definition(self):
        assert is_heading("Q4 FY2027 Outlook") and is_heading("CFO Commentary on Second Quarter Fiscal 2027 Results")
        assert is_definition("GAAP operating margin is the proportion of GAAP income from operations as a percentage of GAAP revenue.")
        assert ground_item_quote(self.TEXT, "GAAP operating margin is the proportion", 20.1, 20.1) is None
        assert ground_item_quote("Outlook\nQ4 FY2027 Outlook", "Outlook", 130.0, 130.0) is None

    @pytest.mark.parametrize("llm_quote,low,high", [
        ("Q4 FY2027 Outlook", 126.1, 133.9),
        ("Revenue is expected", 126.1, 133.9),
        ("gross margins", 71.0, 72.0),
        ("Revenue:", 130.0, 130.0),
    ])
    def test_every_quote_contains_the_guided_value_and_is_not_heading_or_definition(self, llm_quote, low, high):
        q, a, b = ground_item_quote(self.TEXT, llm_quote, low, high)
        assert q in self.TEXT and value_backed_by(q, low, high)
        assert not is_heading(q) and not is_definition(q)

    def test_value_backing(self):
        assert value_backed_by("Revenue is expected to be $130.0 billion, plus or minus 3%.", 126.1, 133.9)
        assert value_backed_by("revenue of $45.9 billion to $46.2 billion", 45.9, 46.2)
        assert not value_backed_by("Revenue grew strongly.", 45.9, 46.2)


# ------------------------------------------------------------------ normalise / stated / consensus

class TestNormalizeAndConsensus:
    TEXT = ("•Initiates third quarter FY27 revenue guidance of $11.42 billion to $11.5 billion, up 11% - 12% Y/Y\n"
            "•Updates full year FY27 GAAP operating margin guidance to 20.1%, and maintains non-GAAP operating margin guidance of 34.3%")
    CTX = ItemContext(TEXT, CRM, "2026-08-26")

    def test_two_items_from_one_sentence_with_bases(self):
        gaap, _ = normalize_item({"quote": "Updates full year FY27 GAAP operating margin guidance to 20.1%", "metric": "operating_margin",
                                  "basis": "gaap", "period_text": "full year FY27", "low": 20.1, "high": 20.1, "unit": "%",
                                  "stated_direction": "none"}, self.CTX)
        non, _ = normalize_item({"quote": "maintains non-GAAP operating margin guidance of 34.3%", "metric": "operating_margin",
                                 "basis": "non_gaap", "period_text": "full year FY27", "low": 34.3, "high": 34.3, "unit": "%",
                                 "stated_direction": "maintained"}, self.CTX)
        assert gaap["basis"] == "gaap" and non["basis"] == "non_gaap"
        assert gaap["period"] == non["period"] == "FY2027"
        assert non["stated_direction"] == "maintained"
        assert gaap["quote"] == non["quote"]  # same full sentence

    def test_rejections(self):
        _, why = normalize_item({"quote": "Initiates third quarter FY27 revenue guidance", "metric": "revenue",
                                 "period_text": "over 20 years", "low": 11.42, "high": 11.5, "unit": "USD billion"},
                                ItemContext("Initiates revenue guidance of $11.42 billion to $11.5 billion over 20 years", CRM, None))
        assert why == "unparsed_period"
        _, why = normalize_item({"quote": "x", "metric": "revenue", "period_text": "Q3 FY27", "low": 99, "high": 101,
                                 "unit": "USD billion"}, self.CTX)
        assert why == "value_not_in_quote"

    def test_stated_direction_requires_the_verb_in_the_quote(self):
        assert stated_direction("Raises FY27 revenue guidance by $200M", None) == "raised"
        assert stated_direction("Revenue is expected to be $130.0 billion", "raised") is None
        assert stated_direction("Updates ... GAAP margin to 20.1%, and maintains non-GAAP margin of 34.3%", "maintained") == "maintained"
        assert stated_direction("Reaffirms full-year outlook of $10 billion", "reaffirmed") == "maintained"

    def test_consensus_requires_two_of_three(self):
        a = {"metric": "revenue", "basis": None, "period": "Q3-FY2027", "low": 11.42, "high": 11.5, "unit": "USD billion", "confidence": 0.9}
        b = {**a, "metric": "eps", "low": 2.1, "high": 2.12, "unit": "USD"}
        items = consensus([[a, b], [a], [dict(a, confidence=0.6)]], min_votes=2)
        assert len(items) == 1 and items[0]["metric"] == "revenue" and items[0]["votes"] == 3
        assert items[0]["confidence"] == pytest.approx(0.8)


# ------------------------------------------------------------------ multi-item extraction (D15)

class TestMultiItemExtraction:
    TEXT = ("Outlook for the fourth quarter of fiscal 2027 is as follows: "
            "Revenue is expected to be $130.0 billion, plus or minus 3%. "
            "GAAP and non-GAAP gross margins are expected to be between 71.0% and 72.0%. "
            "GAAP and non-GAAP operating expenses are expected to be approximately $11.0 billion and $10.7 billion, respectively.")

    def test_chunk_yields_one_signal_per_item(self, tmp_path, monkeypatch):
        import json

        from ecis.db.init_db import init_all
        from ecis.extraction.triangulator import signals_from_items
        from ecis.readers import llm_reader

        monkeypatch.setattr(settings, "db_dir", tmp_path)
        init_all()
        items = {"items": [
            {"quote": "Revenue is expected to be $130.0 billion, plus or minus 3%.", "metric": "revenue",
             "period_text": "fourth quarter of fiscal 2027", "low": 126.1, "high": 133.9, "unit": "USD billion",
             "stated_direction": "none", "confidence": 0.9},
            {"quote": "gross margins are expected to be between 71.0% and 72.0%", "metric": "gross_margin",
             "basis": "gaap_and_non_gaap", "period_text": "fourth quarter of fiscal 2027", "low": 71.0, "high": 72.0,
             "unit": "%", "stated_direction": "none", "confidence": 0.9},
            {"quote": "operating expenses are expected to be approximately $11.0 billion", "metric": "operating_expenses",
             "basis": "gaap", "period_text": "fourth quarter of fiscal 2027", "low": 11.0, "high": 11.0, "unit": "USD billion",
             "stated_direction": "none", "confidence": 0.8},
            {"quote": "and $10.7 billion, respectively", "metric": "operating_expenses", "basis": "non_gaap",
             "period_text": "fourth quarter of fiscal 2027", "low": 10.7, "high": 10.7, "unit": "USD billion",
             "stated_direction": "none", "confidence": 0.8},
        ], "reasoning": "four items"}
        prompts = []

        def fake_call(messages, temperature=0.0, model=None, *, purpose="extraction", ticker=None, json_mode=False):
            assert json_mode is True
            prompts.append((purpose, messages[-1]["content"]))
            if purpose == "verification":
                return json.dumps({"checks": [{"index": i, "action": "keep"} for i in range(4)]}), 0
            return json.dumps(items), 0

        monkeypatch.setattr(llm_reader, "_call_llm", fake_call)
        monkeypatch.setattr(llm_reader, "_build_context", lambda *a, **k: ("", ""))
        ctx = ItemContext(self.TEXT, NVDA, "2026-11-17")
        from ecis.extraction.guidance_items import normalize_raw

        res = llm_reader.read_chunk_items(self.TEXT, "NVDA", lambda raw: normalize_raw(raw, ctx), model="m")
        assert len(res["items"]) == 4 and res["direction"] == "guidance", (res["rejected_items"], [(i["metric"], i["basis"]) for i in res["items"]])

        verification_prompt = next(p for purpose, p in prompts if purpose == "verification")
        assert "initiated" not in verification_prompt.lower()
        assert "raised" not in verification_prompt.lower()

        chunk = {"chunk_index": 2, "text": self.TEXT, "ticker": "NVDA", "transcript_date": "2026-11-17",
                 "section_label": "prepared_remarks", "speaker": "", "char_start": 100, "char_end": 100 + len(self.TEXT),
                 "source_type": "edgar", "release_regions": ["outlook"]}
        sigs = signals_from_items(chunk, res)
        assert len(sigs) == 4
        assert {(s.guidance_metric, s.guidance_basis) for s in sigs} == {
            ("revenue", "unspecified"), ("gross_margin", "gaap_and_non_gaap"),
            ("operating_expenses", "gaap"), ("operating_expenses", "non_gaap")}
        assert all(s.direction.value == "initiated" and s.guidance_period == "Q4-FY2027" for s in sigs)
        for s in sigs:
            assert s.supporting_quote in self.TEXT and value_backed_by(s.supporting_quote, s.value_low, s.value_high)
            assert self.TEXT[s.character_offsets[0] - 100:s.character_offsets[1] - 100] == s.supporting_quote

    def test_items_prompt_does_not_ask_the_llm_for_a_direction_label(self):
        from ecis.readers import llm_reader

        p = llm_reader._ITEMS_SYSTEM_PROMPT
        assert '{"items":[' in p and " sd " in p and " p " in p   # compact keys
        assert "initiated" not in p and "\"b\"" not in p           # no basis key: basis comes from the text
        assert "is it actually" not in llm_reader._VERIFICATION_TEMPLATE


class TestPlusMinusAndFuturePeriods:
    def test_plus_minus_percent_and_basis_points(self):
        from ecis.extraction.guidance_items import apply_plus_minus

        assert apply_plus_minus(130.0, "3%", "USD billion") == (126.1, 133.9)
        assert apply_plus_minus(74.0, "50 basis points", "%") == (73.5, 74.5)
        assert apply_plus_minus(74.0, "0.5 points", "%") == (73.5, 74.5)
        assert apply_plus_minus(10.0, None, "USD billion") is None

    def test_normalize_applies_plus_minus_from_plain_numbers(self):
        text = "Revenue for the fourth quarter of fiscal 2027 is expected to be $130.0 billion, plus or minus 3%."
        item, why = normalize_item({"quote": "Revenue for the fourth quarter of fiscal 2027 is", "metric": "revenue",
                                    "period_text": "fourth quarter of fiscal 2027", "low": 130.0, "high": 130.0,
                                    "plus_minus": "3%", "unit": "USD billion"}, ItemContext(text, NVDA, "2026-11-17"))
        assert why is None and (item["low"], item["high"]) == (126.1, 133.9)
        assert item["quote"] == text  # 12-word locator widened to the full sentence

    def test_reported_quarter_is_not_guidance(self):
        """A results table row for the quarter just reported must not become 'guidance'."""
        text = "Revenue: Q2 FY27 $96,221 | Q1 FY27 $81,615 | Q2 FY26 $46,743"
        _, why = normalize_item({"quote": "Revenue: Q2 FY27 $96,221", "metric": "revenue", "period_text": "Q2 FY27",
                                 "low": 96221, "high": 96221, "unit": "USD million"}, ItemContext(text, NVDA, "2026-08-26"))
        assert why == "period_not_future"

    def test_future_periods_pass(self):
        from ecis.extraction.guidance_items import period_is_future

        assert period_is_future("Q3-FY2027", NVDA, "2026-08-26")      # next quarter
        assert period_is_future("FY2027", NVDA, "2026-08-26")         # current fiscal year still open
        assert period_is_future("H2-FY2027", CRM, "2026-08-26")
        assert not period_is_future("Q2-FY2027", NVDA, "2026-08-26")  # just reported
        assert not period_is_future("FY2026", CRM, "2026-05-27")      # already ended
        assert not period_is_future("H1-FY2027", CRM, "2026-08-26")   # Q2 reported → H1 over


# ================================================================ fix round 3: trust the text

from ecis.extraction.guidance_items import normalize_raw, quote_values, split_respectively  # noqa: E402


class TestStrictValues:
    """D24: low/high must be literal numbers in the quote (after its own plus-or-minus)."""

    def test_literal_range(self):
        assert quote_values("GAAP diluted EPS: Q2 $1.74 - $1.76 | FY27 $7.93 - $7.99", 1.74, 1.76)[:2] == (1.74, 1.76)

    def test_near_miss_is_rejected(self):
        assert quote_values("GAAP diluted EPS: Q2 $1.74 - $1.76 | FY27 $7.93 - $7.99", 1.73, 1.75) is None

    def test_plus_minus_from_the_quote(self):
        q = "Revenue is expected to be $130.0 billion, plus or minus 3%."
        assert quote_values(q, 130.0, 130.0)[:2] == (126.1, 133.9)
        assert quote_values(q, 126.1, 133.9)[:2] == (126.1, 133.9)
        assert quote_values(q, 126.0, 134.0) is None
        assert quote_values("gross margins are expected to be 74.0%, plus or minus 50 basis points.", 74.0, 74.0)[:2] == (73.5, 74.5)

    def test_model_plus_minus_without_the_quote_saying_so_is_ignored(self):
        text = "Revenue is expected to be $130.0 billion."
        item, why = normalize_item({"quote": text, "metric": "revenue", "period_text": "Q4 FY27", "low": 130.0,
                                    "high": 130.0, "plus_minus": "3%", "unit": "USD billion"}, ItemContext(text, NVDA, "2026-11-17"))
        assert (item["low"], item["high"]) == (130.0, 130.0)


class TestPeriodsFromText:
    """D23: period from the quote / header first, model only as fallback; disagreement flagged."""

    def test_header_line_overrides_model_period_and_flags_it(self):
        text = ("Outlook for the third quarter of fiscal 2027 is as follows:\n"
                "•GAAP and non-GAAP gross margins are expected to be 74.0%, plus or minus 50 basis points.")
        item, _ = normalize_item({"quote": "GAAP and non-GAAP gross margins", "metric": "gross_margin",
                                  "period_text": "full year fiscal 2027", "low": 74.0, "high": 74.0, "unit": "%"},
                                 ItemContext(text, NVDA, "2026-08-26"))
        assert item["period"] == "Q3-FY2027" and item["period_source"] == "header" and item["period_conflict"] is True

    def test_value_local_period_in_a_multi_period_row(self):
        text = "GAAP diluted net income per share range (1)(2): Q2 $1.74 - $1.76 | FY27 $7.93 - $7.99"
        ctx = ItemContext(text, CRM, "2026-05-27")
        q2, _ = normalize_item({"quote": text[:30], "metric": "eps", "period_text": "FY27", "low": 1.74, "high": 1.76, "unit": "USD"}, ctx)
        fy, _ = normalize_item({"quote": text[:30], "metric": "eps", "period_text": "Q2", "low": 7.93, "high": 7.99, "unit": "USD"}, ctx)
        assert q2["period"] == "Q2-FY2027" and q2["period_conflict"] is True
        assert fy["period"] == "FY2027" and fy["period_conflict"] is True

    def test_model_period_used_only_when_text_has_none(self):
        text = "Revenue is expected to be $130.0 billion."
        item, _ = normalize_item({"quote": text, "metric": "revenue", "period_text": "fourth quarter of fiscal 2027",
                                  "low": 130.0, "high": 130.0, "unit": "USD billion"}, ItemContext(text, NVDA, "2026-11-17"))
        assert item["period"] == "Q4-FY2027" and item["period_source"] == "model" and item["period_conflict"] is False


class TestBasisFromText:
    """D22: basis from the quote / table row; unspecified links only to a unique candidate."""

    def test_basis_from_the_value_clause(self):
        text = "•Updates full year FY27 GAAP operating margin guidance to 20.1%, and maintains non-GAAP operating margin guidance of 34.3%"
        ctx = ItemContext(text, CRM, "2026-08-26")
        g, _ = normalize_item({"quote": text[:40], "metric": "operating_margin", "period_text": "FY27", "low": 20.1, "high": 20.1,
                               "unit": "%", "basis": "non_gaap", "stated_direction": "maintained"}, ctx)
        n, _ = normalize_item({"quote": text[:40], "metric": "operating_margin", "period_text": "FY27", "low": 34.3, "high": 34.3,
                               "unit": "%", "basis": "gaap"}, ctx)
        assert g["basis"] == "gaap" and n["basis"] == "non_gaap"          # model's basis ignored
        assert g["stated_direction"] is None and n["stated_direction"] == "maintained"  # verb is in the 34.3% clause

    def test_table_header_basis(self):
        text = "Revenue | Q3 FY27 Guidance | GAAP: $11.42 - $11.5 billion"
        item, _ = normalize_item({"quote": text, "metric": "revenue", "period_text": "Q3 FY27", "low": 11.42, "high": 11.5,
                                  "unit": "USD billion"}, ItemContext(text, CRM, "2026-08-26"))
        assert item["basis"] == "gaap" and item["unit"] == "USD billion" and item["period"] == "Q3-FY2027"

    def test_no_basis_words_is_unspecified(self):
        text = "Salesforce raises full year FY27 revenue guidance to $46.1 billion to $46.4 billion."
        item, _ = normalize_item({"quote": text, "metric": "revenue", "period_text": "FY27", "low": 46.1, "high": 46.4,
                                  "unit": "USD billion"}, ItemContext(text, CRM, "2026-08-26"))
        assert item["basis"] == "unspecified"

    def test_unspecified_links_only_to_a_unique_candidate(self):
        item = {**_item(46.1, 46.4), "basis": "unspecified"}
        one = [{"signal_id": 7, "transcript_date": "2026-05-27", "value_low": 45.9, "value_high": 46.2,
                "value_unit": "USD billion", "guidance_basis": "gaap"}]
        r = resolve_direction("CRM", item, "2026-08-26", lambda *a: one)
        assert r["prior_signal_id"] == 7 and r["direction"] == "raised" and r["prior_match"] == "unique_compatible"
        two = one + [{"signal_id": 8, "transcript_date": "2026-05-27", "value_low": 45.0, "value_high": 45.3,
                      "value_unit": "USD billion", "guidance_basis": "non_gaap"}]
        r = resolve_direction("CRM", item, "2026-08-26", lambda *a: two)
        assert r["prior_signal_id"] is None and r["direction"] == "initiated" and r["prior_match"] == "ambiguous"

    def test_exact_basis_wins_over_compatible(self):
        item = {**_item(20.1, 20.1, metric="operating_margin", unit="%"), "basis": "gaap"}
        rows = [{"signal_id": 9, "transcript_date": "2026-05-27", "value_low": 34.3, "value_high": 34.3, "value_unit": "%", "guidance_basis": "non_gaap"},
                {"signal_id": 5, "transcript_date": "2026-05-27", "value_low": 20.6, "value_high": 20.6, "value_unit": "%", "guidance_basis": "gaap"}]
        r = resolve_direction("CRM", item, "2026-08-26", lambda *a: rows)
        assert r["prior_signal_id"] == 5 and r["direction"] == "lowered" and r["prior_match"] == "exact"


class TestRespectively:
    """D25: 'A and B, respectively' → one item per value."""

    def test_split_opex(self):
        q = "•GAAP and non-GAAP operating expenses are expected to be approximately $11.0 billion and $10.7 billion, respectively."
        parts = split_respectively(q)
        assert [(p["basis"], p["value"]) for p in parts] == [("gaap", 11.0), ("non_gaap", 10.7)]
        items, why = normalize_raw({"quote": q, "metric": "operating_expenses", "period_text": "Q4 FY27", "low": 10.7,
                                    "high": 11.0, "unit": "USD billion"}, ItemContext(q, NVDA, "2026-11-17"))
        assert why is None
        assert [(i["basis"], i["low"], i["high"], i["unit"]) for i in items] == [
            ("gaap", 11.0, 11.0, "USD billion"), ("non_gaap", 10.7, 10.7, "USD billion")]

    def test_split_with_trailing_plus_minus(self):
        q = "GAAP and non-GAAP gross margins are expected to be 74.8% and 75.0%, respectively, plus or minus 50 basis points."
        items, _ = normalize_raw({"quote": q, "metric": "gross_margin", "period_text": "Q1 FY28", "low": 74.8, "high": 74.8,
                                  "unit": "%"}, ItemContext(q, NVDA, "2027-02-25"))
        assert [(i["basis"], i["low"], i["high"]) for i in items] == [("gaap", 74.3, 75.3), ("non_gaap", 74.5, 75.5)]

    def test_no_respectively_no_split(self):
        assert split_respectively("Revenue of $11.27 billion to $11.35 billion, up 10% - 11% Y/Y and 10% in CC") is None


class TestDuplicateMerge:
    """D27: same ticker/metric/basis/period/values on the same filing date → one signal, all quotes kept."""

    def test_press_release_and_cfo_commentary_merge(self, tmp_path, monkeypatch):
        from ecis.db.init_db import get_connection, init_all
        from ecis.extraction.triangulator import log_or_merge_item, signals_from_items

        monkeypatch.setattr(settings, "db_dir", tmp_path)
        init_all()
        pr = "•Revenue is expected to be $130.0 billion, plus or minus 3%."
        cfo = "Revenue | Q4 FY2027 Outlook: $130.0 billion, plus or minus 3%"
        ids = []
        for text, src in ((pr, "/raw/edgar/NVDA/2026-11-17_q3fy27pr.htm"), (cfo, "/raw/edgar/NVDA/2026-11-17_q3fy27cfocommentary.htm"),
                          (pr, "/raw/edgar/NVDA/2026-11-17_q3fy27pr.htm")):
            chunk = {"chunk_index": 0, "text": text, "ticker": "NVDA", "transcript_date": "2026-11-17",
                     "section_label": "prepared_remarks", "speaker": "", "char_start": 0, "char_end": len(text),
                     "source_type": "edgar", "source_file": src, "source_url": "https://www.sec.gov/x/" + src.rsplit("/", 1)[-1]}
            item = {"quote": text, "quote_start": 0, "quote_end": len(text), "metric": "revenue", "basis": "unspecified",
                    "period": "Q4-FY2027", "low": 126.1, "high": 133.9, "unit": "USD billion", "confidence": 0.9}
            [sig] = signals_from_items(chunk, {"items": [item], "llm_model": "m"})
            ids.append(log_or_merge_item(sig))
        assert [m for _, m in ids] == [False, True, True] and len({i for i, _ in ids}) == 1
        conn = get_connection("signals")
        assert conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0] == 1
        quotes = [r[0] for r in conn.execute("SELECT supporting_quote FROM signal_sources ORDER BY source_id")]
        assert quotes == [pr, cfo, pr]

    def test_different_values_or_dates_do_not_merge(self, tmp_path, monkeypatch):
        from ecis.db.init_db import get_connection, init_all
        from ecis.extraction.triangulator import log_or_merge_item, signals_from_items

        monkeypatch.setattr(settings, "db_dir", tmp_path)
        init_all()
        text = "Revenue is expected to be $130.0 billion."
        for day, lo in (("2026-11-17", 130.0), ("2026-11-17", 131.0), ("2027-02-25", 130.0)):
            chunk = {"chunk_index": 0, "text": text, "ticker": "NVDA", "transcript_date": day, "section_label": "prepared_remarks",
                     "speaker": "", "char_start": 0, "char_end": len(text), "source_type": "edgar"}
            item = {"quote": text, "metric": "revenue", "basis": "unspecified", "period": "Q4-FY2028", "low": lo, "high": lo,
                    "unit": "USD billion", "confidence": 0.9}
            [sig] = signals_from_items(chunk, {"items": [item], "llm_model": "m"})
            log_or_merge_item(sig)
        assert get_connection("signals").execute("SELECT COUNT(*) FROM signals").fetchone()[0] == 3


class TestTableRowSplitting:
    """D21: chunks with many table rows are split so one call doesn't emit huge output."""

    def test_split_keeps_header_and_row_limit(self):
        from ecis.readers.llm_reader import split_for_llm

        text = "Guidance\nQ3 FY27 Guidance | GAAP | Non-GAAP\n" + "\n".join(
            f"Metric {i} | Q3 FY27 Guidance | GAAP: {i}.5%" for i in range(23))
        parts = split_for_llm(text, max_rows=10)
        assert len(parts) == 3
        assert all(sum(": " in l and "%" in l for l in p.split("\n")) <= 10 for p in parts)
        assert all("Q3 FY27 Guidance | GAAP | Non-GAAP" in p for p in parts)
        assert split_for_llm("One sentence. Revenue: $1.0 billion", max_rows=10) == ["One sentence. Revenue: $1.0 billion"]


# ================================================================ fix round 4: D28 / D29 / D31 / D32

from ecis.extraction.guidance_items import (  # noqa: E402
    delta_check, find_deltas, mask_footnotes, metric_from_text, range_expressions,
)


class TestRangesMustBeOneExpression:
    """D28: two separate numbers are never a range."""

    @pytest.mark.parametrize("text,lo,hi", [
        ("revenue of $45.9 billion to $46.2 billion", 45.9, 46.2),
        ("EPS: $1.74 - $1.76", 1.74, 1.76),
        ("tax rates to be between 16.0% and 18.0%", 16.0, 18.0),
        ("growth of 11% – 12% Y/Y", 11.0, 12.0),
    ])
    def test_range_expressions_accepted(self, text, lo, hi):
        assert quote_values(text, lo, hi)[:2] == (lo, hi)

    @pytest.mark.parametrize("text,lo,hi", [
        ("Updates GAAP operating margin guidance to 20.1%, and maintains non-GAAP operating margin guidance of 34.3%", 20.1, 34.3),
        ("Operating margin: 20.6% | 34.3%", 20.6, 34.3),
        ("Diluted net income per share: $10.21 - $10.25 | $16.67 - $16.71", 10.21, 16.71),
        ("approximately $11.0 billion and $10.7 billion, respectively", 10.7, 11.0),
    ])
    def test_separate_numbers_rejected(self, text, lo, hi):
        assert quote_values(text, lo, hi) is None

    def test_each_separate_value_is_its_own_item(self):
        text = "•Updates full year FY27 GAAP operating margin guidance to 20.1%, and maintains non-GAAP operating margin guidance of 34.3%"
        ctx = ItemContext(text, CRM, "2026-08-26")
        bad, why = normalize_raw({"quote": text[:30], "metric": "operating_margin", "period_text": "FY27", "low": 20.1, "high": 34.3, "unit": "%"}, ctx)
        assert bad == [] and why == "value_not_in_quote"
        g, _ = normalize_item({"quote": text[:30], "metric": "operating_margin", "period_text": "FY27", "low": 20.1, "high": 20.1, "unit": "%"}, ctx)
        n, _ = normalize_item({"quote": text[:30], "metric": "operating_margin", "period_text": "FY27", "low": 34.3, "high": 34.3, "unit": "%"}, ctx)
        assert (g["basis"], g["low"]) == ("gaap", 20.1) and (n["basis"], n["low"]) == ("non_gaap", 34.3)

    def test_plus_minus_is_a_range_expression(self):
        assert quote_values("Revenue is expected to be $130.0 billion, plus or minus 3%.", 126.1, 133.9)[:2] == (126.1, 133.9)


class TestFootnotes:
    """D29: footnote markers are not numbers."""

    def test_mask(self):
        assert mask_footnotes("Non-GAAP operating margin (1): 34.3%") == "Non-GAAP operating margin    : 34.3%"
        assert "2" not in mask_footnotes("Revenue[2] grew") and "¹" not in mask_footnotes("Revenue¹ grew")
        assert "(0.12)" in mask_footnotes("Diluted EPS: (0.12)")  # negative values stay

    def test_footnote_cannot_be_a_bound(self):
        assert quote_values("Non-GAAP operating margin (1): 34.3%", 1, 34.3) is None
        assert quote_values("Non-GAAP operating margin (1): 34.3%", 34.3, 34.3)[:2] == (34.3, 34.3)
        t = "GAAP diluted net income per share range (1)(2): Q2 $1.74 - $1.76"
        assert range_expressions(t) == [(1.74, 1.76, t.index("$1.74"))]


class TestDeltas:
    """D31: 'raises/lowers ... by $X' is a delta, never a level."""

    def test_find(self):
        [d] = find_deltas("Raises FY27 revenue guidance by $200M, $300M in CC")
        assert d["value"] == 200 and d["sign"] == 1
        [d] = find_deltas("The company lowered its outlook by approximately $50 million.")
        assert d["value"] == 50 and d["sign"] == -1
        assert find_deltas("Revenue up 11% Y/Y to $46.1 billion") == []

    def test_delta_item_not_level(self):
        text = "cRPO growth accelerates to 14% Y/Y CC; Raises FY27 revenue guidance by $200M, $300M in CC"
        items, why = normalize_raw({"quote": "Raises FY27 revenue guidance", "metric": "revenue", "period_text": "FY27",
                                    "low": 200, "high": 300, "unit": "USD million"}, ItemContext(text, CRM, "2026-08-26"))
        assert why is None and len(items) == 1
        d = items[0]
        assert d["kind"] == "delta" and d["metric"] == "revenue" and d["period"] == "FY2027"
        assert d["delta"] == 200 and d["unit"] == "USD million" and d["stated_direction"] == "raised"

    def test_delta_check(self):
        assert delta_check(200, "USD million", 0.2, "USD billion") == "consistent"
        assert delta_check(200, "USD million", 0.5, "USD billion") == "inconsistent"
        assert delta_check(200, "USD million", -0.2, "USD billion") == "inconsistent"
        assert delta_check(200, "USD million", None, "USD billion") == "no_prior"
        assert delta_check(0.5, "%", 0.2, "USD billion") == "unit_mismatch"

    def test_deltas_attach_to_level_signal_and_never_become_signals(self, tmp_path, monkeypatch):
        from ecis.db.init_db import init_all
        from ecis.extraction.triangulator import apply_stated_deltas, signals_from_items

        monkeypatch.setattr(settings, "db_dir", tmp_path)
        init_all()
        text = "Raises FY27 revenue guidance by $200M. Revenue | Full Year FY27 Guidance | GAAP: $46.1 - $46.4 billion"
        level = {"kind": "level", "quote": text[39:], "quote_start": 39, "quote_end": len(text), "metric": "revenue",
                 "basis": "gaap", "period": "FY2027", "low": 46.1, "high": 46.4, "unit": "USD billion", "confidence": 0.9}
        delta = {"kind": "delta", "quote": text[:38], "metric": "revenue", "basis": "unspecified", "period": "FY2027",
                 "delta": 200.0, "unit": "USD million", "low": 200.0, "high": 200.0, "confidence": 0.9}
        chunk = {"chunk_index": 0, "text": text, "ticker": "CRM", "transcript_date": "2026-08-26", "section_label": "prepared_remarks",
                 "speaker": "", "char_start": 0, "char_end": len(text), "source_type": "edgar"}
        prior = [{"signal_id": 1, "transcript_date": "2026-05-27", "value_low": 45.9, "value_high": 46.2,
                  "value_unit": "USD billion", "guidance_basis": "gaap"}]
        sigs = signals_from_items(chunk, {"items": [level, delta], "llm_model": "m"}, fetch_prior=lambda *a: prior)
        assert len(sigs) == 1 and sigs[0].direction.value == "raised"   # the delta is not a signal
        [s], unattached = apply_stated_deltas(sigs, [delta])
        assert unattached == 0 and s.stated_delta == 200 and s.stated_delta_unit == "USD million"
        assert s.delta_check == "consistent"                              # +$0.20B computed vs +$200M stated


class TestMetricFromText:
    """D32: metric from the row label / nearby noun phrase; model only as fallback, flagged."""

    @pytest.mark.parametrize("quote,value,expected", [
        ("Shares used in computing diluted net income per share (millions) (5): 823 | 839", "823", "diluted_shares"),
        ("Operating cash flow growth: Approximately 4% - 5% | N/A", "4%", "operating_cash_flow_growth"),
        ("Revenue growth (2) | Full Year FY27 Guidance | GAAP: 11% - 12%", "11%", "revenue_growth"),
        ("Raises full year FY27 subscription and support revenue growth guidance to slightly above 12% Y/Y", "12%",
         "subscription_and_support_revenue_growth"),
        ("GAAP gross margin | Q4 FY2027 Outlook | ($ in billions): 71.0% - 72.0%", "71.0%", "gross_margin"),
        ("Revenue is expected to be $130.0 billion, plus or minus 3%.", "130.0", "revenue"),
    ])
    def test_metric(self, quote, value, expected):
        assert metric_from_text(quote, quote.index(value)) == expected

    def test_model_metric_overridden_and_flagged(self):
        text = "Operating cash flow growth: Approximately 4% - 5% | N/A"
        item, _ = normalize_item({"quote": text, "metric": "capex", "period_text": "FY27", "low": 4, "high": 5, "unit": "%"},
                                 ItemContext(text, CRM, "2026-08-26"))
        assert item["metric"] == "operating_cash_flow_growth" and item["metric_source"] == "text" and item["metric_conflict"] is True

    def test_share_count_is_not_eps(self):
        text = "Shares used in computing diluted net income per share (millions) (5): 823 | 839"
        item, _ = normalize_item({"quote": text, "metric": "eps", "period_text": "FY27", "low": 839, "high": 839, "unit": "USD million"},
                                 ItemContext(text, CRM, "2026-08-26"))
        assert item["metric"] == "diluted_shares" and item["unit"] == "shares million"
