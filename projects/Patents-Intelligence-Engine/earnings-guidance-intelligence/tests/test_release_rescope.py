"""Earnings-release rescope: EDGAR Item 2.02 selection, exhibit picking, tables,
safe-harbor stripping, and transcript-feature gating."""

import pytest

from ecis.config.settings import settings
from ecis.ingestion.edgar_fetcher import (
    parse_exhibit_index,
    pick_earnings_exhibits,
    select_earnings_filings,
)
from ecis.preprocessing.boilerplate import is_disclaimer_paragraph, strip_boilerplate
from ecis.preprocessing.cleaner import clean_edgar_html


def _recent(rows):
    keys = ("form", "items", "filingDate", "reportDate", "accessionNumber", "primaryDocument")
    return {k: [r[i] for r in rows] for i, k in enumerate(keys)}


# newest first, as the SEC submissions API returns them
RECENT = _recent([
    ("8-K", "5.02,9.01", "2025-11-05", "2025-11-03", "0001-25-000009", "d9.htm"),
    ("8-K", "2.02,9.01", "2025-10-30", "2025-10-30", "0001-25-000008", "d8.htm"),
    ("8-K/A", "2.02", "2025-08-05", "2025-07-31", "0001-25-000007", "d7.htm"),
    ("10-Q", "", "2025-08-01", "2025-06-30", "0001-25-000006", "q.htm"),
    ("8-K", "2.02,7.01,9.01", "2025-07-31", "2025-07-31", "0001-25-000005", "d5.htm"),
    ("8-K", "2.02", "2025-07-10", "2025-07-09", "0001-25-000004", "d4.htm"),  # same quarter, prelim
    ("8-K", "2.02,9.01", "2025-05-01", "2025-05-01", "0001-25-000003", "d3.htm"),
    ("8-K", "1.01", "2025-03-01", "2025-03-01", "0001-25-000002", "d2.htm"),
])


class TestFilingSelection:
    def test_only_item_202_8k(self):
        got = select_earnings_filings(RECENT, max_quarters=10)
        assert [f["accession"] for f in got] == [
            "0001-25-000008", "0001-25-000005", "0001-25-000004", "0001-25-000003",
        ]
        assert all(f["form"] == "8-K" and "2.02" in f["items"] for f in got)

    def test_max_quarters_counts_distinct_quarters(self):
        got = select_earnings_filings(RECENT, max_quarters=2)
        assert {f["quarter"] for f in got} == {"2025-Q4", "2025-Q3"}
        assert len(got) == 3  # Q3 has a release and a preliminary release

    def test_max_quarters_one(self):
        got = select_earnings_filings(RECENT, max_quarters=1)
        assert [f["accession"] for f in got] == ["0001-25-000008"]


INDEX_HTML = """
<table class="tableFile" summary="Document Format Files">
<tr><th>Seq</th><th>Description</th><th>Document</th><th>Type</th><th>Size</th></tr>
<tr><td>1</td><td>8-K</td><td><a href="/ix?doc=/Archives/edgar/data/1/000125000008/d8.htm">d8.htm</a></td><td>8-K</td><td>30000</td></tr>
<tr><td>2</td><td>PRESS RELEASE</td><td><a href="/Archives/edgar/data/1/000125000008/ex991.htm">ex991.htm</a></td><td>EX-99.1</td><td>90000</td></tr>
<tr><td>3</td><td>CFO COMMENTARY</td><td><a href="/Archives/edgar/data/1/000125000008/ex992.htm">ex992.htm</a></td><td>EX-99.2</td><td>40000</td></tr>
<tr><td>4</td><td>INVESTOR PRESENTATION</td><td><a href="/Archives/edgar/data/1/000125000008/ex993.pdf">ex993.pdf</a></td><td>EX-99.3</td><td>900000</td></tr>
<tr><td>5</td><td>SUPPLEMENTAL DATA</td><td><a href="/Archives/edgar/data/1/000125000008/ex994.htm">ex994.htm</a></td><td>EX-99.4</td><td>5000</td></tr>
<tr><td>6</td><td>GRAPHIC</td><td><a href="/Archives/edgar/data/1/000125000008/logo.jpg">logo.jpg</a></td><td>GRAPHIC</td><td>500</td></tr>
</table>"""


class TestExhibitPicking:
    def test_parse_index(self):
        rows = parse_exhibit_index(INDEX_HTML)
        assert rows[0] == {"description": "8-K", "document": "d8.htm", "type": "8-K"}
        assert len(rows) == 6

    def test_picks_press_release_and_cfo_commentary_only(self):
        picked = pick_earnings_exhibits(parse_exhibit_index(INDEX_HTML))
        assert [p["document"] for p in picked] == ["ex991.htm", "ex992.htm"]


class TestTables:
    def test_guidance_table_rows_stay_intact(self):
        html = """<table>
        <tr><td>(in millions)</td><td>Q4 FY25</td><td></td><td>FY25</td></tr>
        <tr><td>Revenue</td><td>$</td><td>4,100</td><td>—</td><td>$</td><td>4,300</td><td></td><td>$16,000</td></tr>
        <tr><td>Gross margin</td><td>45</td><td>%</td><td>46</td><td>%</td></tr>
        <tr><td>Diluted EPS</td><td>(</td><td>0.12</td><td>)</td><td>$2.10</td></tr>
        </table>"""
        text = clean_edgar_html(html)
        # D26 format: one line per value with row label and column header path
        assert "Revenue | Q4 FY25 | (in millions): $4,100–$4,300" in text
        assert "Revenue | FY25 | (in millions): $16,000" in text
        assert "Gross margin | Q4 FY25 | (in millions): 45%" in text
        assert "Gross margin | FY25 | (in millions): 46%" in text
        assert "Diluted EPS | Q4 FY25 | (in millions): (0.12)" in text
        assert "Diluted EPS | FY25 | (in millions): $2.10" in text

    def test_values_take_the_header_of_their_own_grid_column(self):
        html = """<table><tr><td></td><td>Q4 FY25</td><td>FY25</td></tr>
        <tr><td>Opex</td><td></td><td>$1.2B</td></tr></table>"""
        assert "Opex | FY25: $1.2B" in clean_edgar_html(html)

    def test_layout_table_prose_kept_as_paragraph(self):
        prose = "Acme today announced results for its fiscal third quarter. " * 5
        text = clean_edgar_html(f"<table><tr><td>{prose}</td></tr></table>")
        assert "Acme today announced results" in text and ":" not in text.split("\n")[0][:10]

    def test_inline_tags_do_not_split_sentences(self):
        text = clean_edgar_html("<p>Acme <b>raised</b> its <span>full-year</span> outlook.</p>")
        assert "Acme raised its full-year outlook." in text

    def test_hidden_xbrl_header_removed(self):
        text = clean_edgar_html('<div style="display:none">0000320193 false</div><p>Revenue rose.</p>')
        assert "0000320193" not in text and "Revenue rose." in text


SAFE_HARBOR = (
    "This press release contains forward-looking statements within the meaning of the "
    "Private Securities Litigation Reform Act of 1995. Actual results could differ materially "
    "because of risks and uncertainties described in our Annual Report on Form 10-K. "
    "Acme undertakes no obligation to update any forward-looking statement."
)


class TestSafeHarbor:
    def test_safe_harbor_paragraph_removed(self):
        out = strip_boilerplate(f"Revenue rose 12%.\n\n{SAFE_HARBOR}\n\nAcme raised its outlook.")
        assert "Private Securities" not in out
        assert "Revenue rose 12%." in out and "Acme raised its outlook." in out

    def test_outlook_sentence_mentioning_forward_looking_is_kept(self):
        text = "Acme's forward-looking non-GAAP EPS outlook is $2.10 to $2.20 for fiscal 2025."
        assert strip_boilerplate(text).strip() == text

    def test_disclaimer_heading_removed(self):
        assert is_disclaimer_paragraph("Forward-Looking Statements")
        assert is_disclaimer_paragraph("Use of Non-GAAP Financial Measures")
        assert not is_disclaimer_paragraph("Fourth Quarter Outlook")

    def test_non_gaap_explainer_removed_but_guidance_kept(self):
        explainer = (
            "Non-GAAP measures should not be considered in isolation or as a substitute for "
            "results prepared in accordance with GAAP."
        )
        guidance = "We expect non-GAAP operating margin of 30% and provide a reconciliation below."
        out = strip_boilerplate(f"{explainer}\n\n{guidance}")
        assert "in isolation" not in out and guidance in out

    def test_end_to_end_release(self):
        html = f"<p>Acme raised guidance.</p><p>Forward-Looking Statements</p><p>{SAFE_HARBOR}</p>"
        text = clean_edgar_html(html)
        assert text == "Acme raised guidance."


class TestTranscriptFeatureGating:
    @pytest.fixture(autouse=True)
    def _dirs(self, tmp_path, monkeypatch):
        monkeypatch.setattr(settings, "raw_edgar_dir", tmp_path / "raw" / "edgar")
        monkeypatch.setattr(settings, "raw_fmp_dir", tmp_path / "raw" / "fmp")
        monkeypatch.setattr(settings, "normalised_dir", tmp_path / "processed" / "normalised")
        monkeypatch.setattr(settings, "transcript_features", "auto")
        self.tmp = tmp_path

    def test_source_detection(self):
        from ecis.config.features import source_from_path

        (self.tmp / "raw" / "edgar" / "ACME").mkdir(parents=True)
        (self.tmp / "raw" / "edgar" / "ACME" / "2025-10-30_ex991.htm").write_text("x")
        assert source_from_path(self.tmp / "raw" / "edgar" / "ACME" / "2025-10-30_ex991.htm") == "edgar"
        assert source_from_path(self.tmp / "processed" / "x" / "2025-10-30_ex991.txt", "ACME") == "edgar"
        assert source_from_path("2025_Q3.txt") == "fmp"
        assert source_from_path("AAA_2023-04-15.txt") == "unknown"

    def test_auto_mode(self):
        from ecis.config.features import transcript_features_enabled

        assert not transcript_features_enabled("edgar")
        assert transcript_features_enabled("fmp")
        assert transcript_features_enabled("unknown")

    def test_on_off_override(self, monkeypatch):
        from ecis.config.features import transcript_features_enabled

        monkeypatch.setattr(settings, "transcript_features", "on")
        assert transcript_features_enabled("edgar")
        monkeypatch.setattr(settings, "transcript_features", "off")
        assert not transcript_features_enabled("fmp")

    def test_normaliser_skips_speakers_and_qa_for_edgar(self):
        from ecis.preprocessing.normaliser import normalise_transcript

        text = "Operator: we will now open the line for questions.\nJohn Smith - CFO: Revenue rose?"
        out = normalise_transcript(text, source="edgar")
        assert "[SECTION: qa]" not in out and "[SPEAKER:" not in out
        assert out.startswith("[SECTION: prepared_remarks]")

    def test_qa_corpus_excludes_edgar_files(self):
        from ecis.guidance_models.qa_parser import iter_normalised_transcripts

        (self.tmp / "raw" / "edgar" / "ACME").mkdir(parents=True)
        (self.tmp / "raw" / "edgar" / "ACME" / "2025-10-30_ex991.htm").write_text("x")
        norm = self.tmp / "processed" / "normalised" / "ACME"
        norm.mkdir(parents=True)
        (norm / "2025-10-30_ex991.txt").write_text("release")
        (norm / "2025_Q3.txt").write_text("call")
        names = [p.name for _, _, p in iter_normalised_transcripts("ACME")]
        assert names == ["2025_Q3.txt"]

    def test_triangulator_neutral_speaker_weight_for_edgar(self, monkeypatch):
        from ecis.extraction.triangulator import triangulate_chunk
        from ecis.schemas.signal import GuidanceDirection

        chunk = {
            "chunk_index": 0, "text": "Acme is raising guidance for the year.", "ticker": "ACME",
            "transcript_date": "2025-10-30", "section_label": "prepared_remarks", "speaker": "",
            "char_start": 0, "char_end": 40, "source_type": "edgar",
            "source_url": "https://www.sec.gov/Archives/edgar/data/1/000125000008/ex991.htm",
        }
        kw = {"matched": True, "direction": "raised", "confidence": 1.0, "phrases": ["raising guidance"]}
        llm = {"direction": "raised", "confidence": 0.9, "supporting_quote": chunk["text"]}
        sig = triangulate_chunk(chunk, kw, {"direction": GuidanceDirection.RAISED, "confidence": 0.8}, llm)
        assert sig.speaker_role is None and sig.speaker_weight == 1.0
        assert sig.source_type == "edgar" and sig.source_url.endswith("ex991.htm")


class TestMultiHeaderTables:
    """D26: each value carries its row label and full column header path."""

    HTML = """<table>
      <tr><td colspan="3"></td><td colspan="6">Q3 FY27 Guidance</td><td colspan="6">Full Year FY27 Guidance</td></tr>
      <tr><td colspan="3"></td><td colspan="3">GAAP</td><td colspan="3">Non-GAAP</td>
          <td colspan="3">GAAP</td><td colspan="3">Non-GAAP</td></tr>
      <tr><td colspan="3">Operating margin</td><td colspan="3">18.2%</td><td colspan="3">33.0%</td>
          <td colspan="3">20.1%</td><td colspan="3">34.3%</td></tr>
      <tr><td colspan="3">Revenue</td><td colspan="3">$11.42 - $11.50 billion</td><td colspan="3">N/A</td>
          <td colspan="3">$46.1 - $46.4 billion</td><td colspan="3">N/A</td></tr>
      <tr><td colspan="15">Includes slightly above 3pts Informatica contribution</td></tr>
    </table>"""

    def test_full_header_path_per_value(self):
        text = clean_edgar_html(self.HTML)
        assert "Operating margin | Q3 FY27 Guidance | GAAP: 18.2%" in text
        assert "Operating margin | Q3 FY27 Guidance | Non-GAAP: 33.0%" in text
        assert "Operating margin | Full Year FY27 Guidance | GAAP: 20.1%" in text
        assert "Operating margin | Full Year FY27 Guidance | Non-GAAP: 34.3%" in text
        assert "Revenue | Full Year FY27 Guidance | GAAP: $46.1 - $46.4 billion" in text
        assert "N/A" not in text.replace("Non-GAAP", "")
        assert "Includes slightly above 3pts Informatica contribution" in text

    def test_split_symbol_cells_under_spanning_headers(self):
        html = """<table>
          <tr><td></td><td colspan="3">Q4 FY2027 Outlook</td></tr>
          <tr><td>GAAP gross margin</td><td>71.0</td><td>%</td><td></td></tr>
          <tr><td>Operating expenses</td><td>$</td><td>11.0</td><td></td></tr>
        </table>"""
        text = clean_edgar_html(html)
        assert "GAAP gross margin | Q4 FY2027 Outlook: 71.0%" in text
        assert "Operating expenses | Q4 FY2027 Outlook: $11.0" in text
