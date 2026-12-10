"""D3: 'initiated' direction and structured guidance numbers (metric, period, low, high, unit)."""

import pytest

from ecis.extraction.guidance_numbers import parse_guidance
from ecis.extraction.triangulator import triangulate_chunk
from ecis.readers.keyword_reader import read_chunk as keyword_read
from ecis.schemas.signal import GuidanceDirection


class TestInitiatedDirection:
    def test_enum_has_initiated(self):
        assert GuidanceDirection("initiated") is GuidanceDirection.INITIATED

    def test_prompt_defines_initiated_and_numbers(self):
        from ecis.readers import llm_reader

        p = llm_reader._SYSTEM_PROMPT
        for word in ('"initiated"', '"metric"', '"period"', '"low"', '"high"', '"unit"'):
            assert word in p
        assert "SAME metric and the SAME period" in p
        assert '"initiated"' in llm_reader._VERIFICATION_TEMPLATE

    @pytest.mark.parametrize("text,direction", [
        ("•Initiates second quarter FY27 revenue guidance of $11.27 billion to $11.35 billion", "initiated"),
        ("Revenue is expected to be $130.0 billion, plus or minus 3%.", "initiated"),
        ("•Raises midpoint of full year FY27 revenue guidance, now expects $45.9 billion to $46.2 billion", "raised"),
        ("•Maintains full year FY27 subscription & support revenue growth guidance of slightly under 12% Y/Y", "maintained"),
        ("The company lowered its full-year operating margin outlook to 18%.", "lowered"),
    ])
    def test_keyword_patterns_on_release_language(self, text, direction):
        assert keyword_read(text)["direction"] == direction

    def test_db_accepts_initiated(self, tmp_path, monkeypatch):
        from ecis.config.settings import settings
        from ecis.db.init_db import get_connection, init_all

        monkeypatch.setattr(settings, "db_dir", tmp_path)
        init_all()
        conn = get_connection("signals")
        conn.execute(
            "INSERT INTO signals (ticker, direction, confidence_raw, source_method, supporting_quote, section_label,"
            " transcript_date, chunk_index, char_start, char_end, guidance_metric, value_low, value_high, value_unit)"
            " VALUES ('X','initiated',0.5,'llm','q','prepared_remarks','2026-01-01',0,0,1,'revenue',1,2,'USD billion')"
        )
        assert conn.execute("SELECT direction FROM signals").fetchone()[0] == "initiated"
        conn.close()

    def test_migration_rebuilds_old_check_constraint_and_keeps_rows(self, tmp_path, monkeypatch):
        import sqlite3

        from ecis.config.settings import settings
        from ecis.db import init_db

        old_schema = init_db._SIGNALS_SCHEMA.replace("'maintained','initiated'", "'maintained'")
        path = tmp_path / "signals.db"
        c = sqlite3.connect(path)
        c.executescript(old_schema)
        c.execute("INSERT INTO signals (ticker, direction, confidence_raw, source_method, supporting_quote,"
                  " section_label, transcript_date, chunk_index, char_start, char_end)"
                  " VALUES ('OLD','raised',0.7,'llm','q','prepared_remarks','2025-01-01',0,0,1)")
        c.commit(); c.close()
        monkeypatch.setattr(settings, "db_dir", tmp_path)
        init_db._MIGRATED_PATHS.discard(str(path))
        conn = init_db.get_connection("signals")
        assert conn.execute("SELECT ticker, direction FROM signals").fetchall()[0][:] == ("OLD", "raised")
        conn.execute("INSERT INTO signals (ticker, direction, confidence_raw, source_method, supporting_quote,"
                     " section_label, transcript_date, chunk_index, char_start, char_end)"
                     " VALUES ('NEW','initiated',0.7,'llm','q','prepared_remarks','2025-01-01',0,0,1)")
        conn.close()


class TestGuidanceNumbers:
    @pytest.mark.parametrize("text,expected", [
        ("now expects full year FY27 revenue of $45.9 billion to $46.2 billion",
         {"metric": "revenue", "period": "FY27", "low": 45.9, "high": 46.2, "unit": "USD billion"}),
        ("Revenue for the fourth quarter of fiscal 2027 is expected to be $130.0 billion, plus or minus 3%.",
         {"metric": "revenue", "period": "Q4 FY27", "low": 126.1, "high": 133.9, "unit": "USD billion"}),
        ("GAAP and non-GAAP gross margins are expected to be 74.0%, plus or minus 50 basis points.",
         {"metric": "gross_margin", "low": 73.5, "high": 74.5, "unit": "%"}),
        ("gross margins are expected to be between 71.0% and 72.0%.",
         {"metric": "gross_margin", "low": 71.0, "high": 72.0, "unit": "%"}),
        ("Initiates second quarter FY27 revenue guidance of $11.27 billion to $11.35 billion",
         {"metric": "revenue", "period": "Q2 FY27", "low": 11.27, "high": 11.35, "unit": "USD billion"}),
        ("Q2 FY27 Guidance GAAP diluted EPS: $2.10 to $2.12",
         {"metric": "eps", "period": "Q2 FY27", "low": 2.10, "high": 2.12, "unit": "USD"}),
    ])
    def test_parse(self, text, expected):
        got = parse_guidance(text)
        for k, v in expected.items():
            assert got[k] == (pytest.approx(v) if isinstance(v, float) else v), (k, got)

    def test_two_measures_with_respectively_is_not_a_range(self):
        got = parse_guidance("operating expenses are expected to be approximately $11.0 billion and $10.7 billion, respectively.")
        assert got["low"] == got["high"] == 11.0

    def test_no_numbers(self):
        got = parse_guidance("We expect continued strength in the data center business.")
        assert got["low"] is None and got["high"] is None


class TestSignalCarriesNumbers:
    TEXT = ("Outlook for the fourth quarter of fiscal 2027 is as follows: "
            "Revenue is expected to be $130.0 billion, plus or minus 3%. "
            "GAAP and non-GAAP gross margins are expected to be between 71.0% and 72.0%.")

    def _chunk(self):
        return {"chunk_index": 0, "text": self.TEXT, "ticker": "NVDA", "transcript_date": "2026-11-17",
                "section_label": "prepared_remarks", "speaker": "", "char_start": 0, "char_end": len(self.TEXT),
                "source_type": "edgar", "release_regions": ["outlook"]}

    def test_initiated_signal_with_numbers_from_quote(self):
        llm = {"direction": "initiated", "confidence": 0.9,
               "supporting_quote": "Revenue is expected to be $130.0 billion, plus or minus 3%.",
               "metric": "revenue", "period": "Q4 FY27", "low": 126.1, "high": 133.9, "unit": "USD billion"}
        sig = triangulate_chunk(self._chunk(), None, None, llm)
        assert sig.direction == GuidanceDirection.INITIATED
        assert sig.guidance_metric == "revenue" and sig.guidance_period == "Q4 FY27"
        assert sig.value_low == pytest.approx(126.1) and sig.value_high == pytest.approx(133.9)
        assert sig.value_unit == "USD billion" and sig.release_region == "outlook"
        assert sig.supporting_quote in self.TEXT

    def test_llm_numbers_fill_gaps_when_quote_has_none(self):
        text = "We expect revenue to grow in line with our plan."
        chunk = dict(self._chunk(), text=text, char_end=len(text))
        llm = {"direction": "initiated", "confidence": 0.8, "supporting_quote": text,
               "metric": "revenue", "period": "FY27", "low": 10, "high": 11, "unit": "USD billion"}
        sig = triangulate_chunk(chunk, None, None, llm)
        assert (sig.value_low, sig.value_high, sig.value_unit, sig.guidance_period) == (10.0, 11.0, "USD billion", "FY27")
