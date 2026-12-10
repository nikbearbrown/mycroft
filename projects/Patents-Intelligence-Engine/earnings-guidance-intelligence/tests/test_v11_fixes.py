"""v1.1 fixes (audit T1–T3): bare-year periods, fiscal-year naming, guidance-table headers,
mixed-scale and compact values. Synthetic text only."""

from ecis.extraction.guidance_items import ItemContext, normalize_raw, quote_values, unit_from_text
from ecis.extraction.periods import FiscalCalendar, bare_year, fye_month_from_mmdd, parse_period
from ecis.ingestion.edgar_fetcher import fiscal_year_naming

CAL = FiscalCalendar()
START_JAN = FiscalCalendar(1, "start")   # names the year ending Jan 2027 "fiscal 2026"
END_JAN = FiscalCalendar(1, "end")       # names it "fiscal 2027"


def raw(quote, low, high=None, period_text="2026", metric="revenue", unit="USD billion"):
    return {"quote": quote, "metric": metric, "period_text": period_text, "low": low,
            "high": high if high is not None else low, "unit": unit, "confidence": 0.9}


# ------------------------------------------------------------------ 1. bare year

class TestBareYear:
    def test_bare_year_is_full_fiscal_year(self):
        for t in ("2026", "for 2026", "2026 guidance", "2026 Outlook", "In 2026, we expect"):
            assert parse_period(t, CAL, "2026-07-16") == "FY2026", t

    def test_dates_comparisons_and_numbers_are_not_bare_years(self):
        for t in ("July 29, 2026", "October 2026", "as of 2.19.2026", "2026 | 2025 | % Change", "$2026 million", "20.26%"):
            assert bare_year(t) is None, t
            assert parse_period(t, CAL, "2026-07-16") is None, t

    def test_explicit_forms_still_win(self):
        assert parse_period("Q2 2026") == "Q2-FY2026"
        assert parse_period("second quarter 2026") == "Q2-FY2026"
        assert parse_period("fiscal 2027") == "FY2027"

    def test_bare_year_sentence_becomes_an_item(self):
        text = "We now expect 2026 operating profit of $10.25-$10.35 billion."
        items, why = normalize_raw(raw(text, 10.25, 10.35, metric="operating_income"), ItemContext(text, CAL, "2026-07-16"))
        assert why is None and items[0]["period"] == "FY2026"

    def test_model_bare_year_needs_forward_looking_text(self):
        # a results table under "2026 | 2025" columns: the model's "2026" must not make it guidance
        text = "Non-GAAP ($ in Millions, except EPS): 2026 | 2025 | % Change\nAdjusted EPS (diluted): $2.90 | $2.77 | 4.7%"
        items, why = normalize_raw(raw("Adjusted EPS (diluted): $2.90 | $2.77 | 4.7%", 2.90, metric="eps", unit="USD"),
                                   ItemContext(text, CAL, "2026-07-16"))
        assert items == [] and why == "unparsed_period"
        text = "Adjusted EPS is expected to be $11.50 to $11.65."
        items, why = normalize_raw(raw(text, 11.50, 11.65, metric="eps", unit="USD"), ItemContext(text, CAL, "2026-07-16"))
        assert why is None and items[0]["period"] == "FY2026"


# ------------------------------------------------------------------ 2. fiscal-year naming

class TestFiscalNaming:
    def test_52_53_week_year_end_early_in_month_is_previous_month(self):
        assert fye_month_from_mmdd("0103") == 12
        assert fye_month_from_mmdd("0201") == 1
        assert fye_month_from_mmdd("0131") == 1
        assert fye_month_from_mmdd("1226") == 12
        assert FiscalCalendar.from_code("FYE:0103") == FiscalCalendar(12, "end")

    def test_code_round_trip(self):
        assert FiscalCalendar.from_code("FYE:0131;NAME:start") == START_JAN
        assert FiscalCalendar.from_code("FYE:0131") == END_JAN                  # old codes default to end
        assert FiscalCalendar.from_code("FYE:1231;NAME:start").naming == "end"  # December: no difference

    def test_start_naming_shifts_the_label_not_the_dates(self):
        from datetime import date
        assert END_JAN.fiscal_year(date(2026, 9, 1)) == 2027
        assert START_JAN.fiscal_year(date(2026, 9, 1)) == 2026
        assert START_JAN.reported_quarter(date(2026, 9, 3)) == (2, 2026)

    def test_start_named_guidance_is_future(self):
        text = "For the third quarter of 2026, the Company expects net revenue of $2.290 billion to $2.320 billion."
        items, why = normalize_raw(raw(text, 2.29, 2.32, period_text="third quarter of 2026"), ItemContext(text, START_JAN, "2026-09-03"))
        assert why is None and items[0]["period"] == "Q3-FY2026"
        text = "Fiscal 2026 diluted earnings per share are expected to be $9.48 to $9.73."
        items, why = normalize_raw(raw(text, 9.48, 9.73, period_text="fiscal 2026", metric="eps", unit="USD"),
                                   ItemContext(text, START_JAN, "2026-09-03"))
        assert why is None and items[0]["period"] == "FY2026"
        # the quarter just reported is still history
        text = "Net revenue for the second quarter of 2026 was $2.53 billion."
        _, why = normalize_raw(raw(text, 2.53, period_text="second quarter of 2026"), ItemContext(text, START_JAN, "2026-09-03"))
        assert why == "period_not_future"

    def test_naming_from_annual_report_facts(self):
        start = [{"form": "10-K", "fp": "FY", "fy": 2025, "filed": "2026-03-17", "accn": "a"},
                 {"form": "10-K", "fp": "FY", "fy": 2024, "filed": "2025-03-27", "accn": "b"}]
        end = [{"form": "10-K", "fp": "FY", "fy": 2026, "filed": "2026-03-31", "accn": "c"},
               {"form": "10-Q", "fp": "Q1", "fy": 2027, "filed": "2026-05-30", "accn": "d"}]
        assert fiscal_year_naming(start, "0131") == "start"
        assert fiscal_year_naming(end, "0201") == "end"
        assert fiscal_year_naming(start, "1231") == "end"
        assert fiscal_year_naming([], "0131") is None

    def test_naming_follows_recent_reports_after_a_relabel(self):
        old = [{"form": "10-K", "fp": "FY", "fy": y - 1, "filed": f"{y}-03-30", "accn": str(y)} for y in range(2010, 2021)]
        new = [{"form": "10-K", "fp": "FY", "fy": y, "filed": f"{y}-03-30", "accn": str(y)} for y in range(2022, 2027)]
        assert fiscal_year_naming(old + new, "0201") == "end"


# ------------------------------------------------------------------ 3. guidance-table headers

class TestTableHeaders:
    TEXT = ("Raising 2026 Profitability Guidance\n"
            "Previous | Current | Change (mid-point)\n"
            "Core Adjusted EBITDA: $37.1 - $37.5 billion | $37.35 - $37.45 billion | +$0.1 billion")

    def test_vintage_columns_fall_back_to_the_table_title(self):
        row = "Core Adjusted EBITDA: $37.1 - $37.5 billion | $37.35 - $37.45 billion | +$0.1 billion"
        for pt in ("Current", "midpoint", "Change (mid-point)", None):
            items, why = normalize_raw(raw(row, 37.35, 37.45, period_text=pt, metric="ebitda"), ItemContext(self.TEXT, CAL, "2026-10-28"))
            assert why is None and items[0]["period"] == "FY2026" and items[0]["period_source"] == "header", pt

    def test_no_period_anywhere_is_still_rejected(self):
        text = "Raising Guidance at the Midpoint\nCore Adjusted EBITDA is expected to be between $37.35 billion and $37.45 billion."
        q = text.splitlines()[1]
        _, why = normalize_raw(raw(q, 37.35, 37.45, period_text="midpoint", metric="ebitda"), ItemContext(text, CAL, "2026-10-28"))
        assert why == "unparsed_period"


# ------------------------------------------------------------------ 4. values

class TestValues:
    Q = "Postpaid net account additions are expected to be between 950 thousand and 1.05 million in 2026."

    def test_mixed_scale_range(self):
        for lo, hi in ((950, 1050), (0.95, 1.05), (950_000, 1_050_000)):
            got = quote_values(self.Q, lo, hi, scaled=True)
            assert got and got[:2] == (0.95, 1.05), (lo, hi)
        assert quote_values(self.Q, 900, 1050, scaled=True) is None

    def test_compact_suffixes(self):
        q = "Operating profit: $9.85 - $10.25B | $10.55 - $10.75B"
        got = quote_values(q, 10_550, 10_750, scaled=True)
        assert got[:2] == (10.55, 10.75) and unit_from_text(q, got[2], None) == "USD billion"
        got = quote_values("Revenue of about $10.55B.", 10_550, 10_550, scaled=True)
        assert got[:2] == (10.55, 10.55)
        assert unit_from_text("$10.55 - $10.75B", 0, None) == "USD billion"
        assert unit_from_text("$850K", 0, None) == "USD thousand"

    def test_reference_checks_unchanged_without_scaled(self):
        assert quote_values(self.Q, 950, 1050) is None
        assert quote_values("Operating profit: $10.55 - $10.75B", 10_550, 10_750) is None

    def test_scaled_values_pass_the_item_check(self):
        items, why = normalize_raw(raw(self.Q, 950, 1050, period_text="2026", metric="net_account_additions", unit="thousand"),
                                   ItemContext(self.Q, CAL, "2026-07-23"))
        assert why is None and (items[0]["low"], items[0]["high"]) == (0.95, 1.05)
