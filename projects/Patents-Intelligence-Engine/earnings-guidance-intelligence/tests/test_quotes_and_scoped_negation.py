"""Supporting quotes are verbatim source spans; negation is sentence- and metric-scoped."""

import pytest

from ecis.extraction.negation import metrics_in, negation_for_quote
from ecis.extraction.quotes import ground_quote, sentence_spans
from ecis.extraction.triangulator import triangulate_chunk
from ecis.schemas.signal import GuidanceDirection

CHUNK = (
    "Acme reported fourth quarter revenue of $4.2 billion, up 12% year over year. "
    "Given strong data center demand, Acme is raising full-year guidance and now expects "
    "revenue of $16.0 billion to $16.4 billion. "
    "We are not raising our capex plan for fiscal 2026. "
    "Gross margin was 45.1%."
)


def _chunk(text=CHUNK):
    return {
        "chunk_index": 0, "text": text, "ticker": "ACME", "transcript_date": "2025-10-30",
        "section_label": "prepared_remarks", "speaker": "", "char_start": 0, "char_end": len(text),
        "source_type": "edgar",
    }


KW = {"matched": True, "direction": "raised", "confidence": 1.0,
      "phrases": ["raising full-year guidance"], "match_count": 1}
FB = {"direction": GuidanceDirection.RAISED, "confidence": 0.8}

LLM_CASES = {
    "verbatim": {"direction": "raised", "confidence": 0.9,
                 "supporting_quote": "Acme is raising full-year guidance and now expects revenue of $16.0 billion"},
    "case_and_spacing": {"direction": "raised", "confidence": 0.9,
                         "supporting_quote": "acme is  RAISING full-year\nguidance"},
    "paraphrase": {"direction": "raised", "confidence": 0.9,
                   "supporting_quote": "Acme raising full-year guidance, expects revenue $16.0 billion to $16.4 billion"},
    "hallucinated": {"direction": "raised", "confidence": 0.9,
                     "supporting_quote": "Management lifted its outlook dramatically amid soaring demand."},
    "empty": {"direction": "raised", "confidence": 0.9, "supporting_quote": ""},
    "none": None,
}


class TestQuotesAreSourceSpans:
    @pytest.mark.parametrize("case", list(LLM_CASES))
    def test_every_signal_quote_is_substring_of_source(self, case):
        signal = triangulate_chunk(_chunk(), KW, FB, LLM_CASES[case])
        assert signal is not None
        assert signal.supporting_quote in CHUNK, (case, signal.supporting_quote)
        assert signal.supporting_quote != "; ".join(KW["phrases"])

    def test_keyword_fallback_uses_the_matching_sentence(self):
        signal = triangulate_chunk(_chunk(), KW, FB, None)
        assert "raising full-year guidance" in signal.supporting_quote
        assert signal.supporting_quote.startswith("Given strong data center demand")

    def test_multiple_keyword_phrases_never_joined_with_semicolons(self):
        kw = dict(KW, phrases=["raising full-year guidance", "raising full-year guidance"])
        signal = triangulate_chunk(_chunk(), kw, FB, None)
        assert ";" not in signal.supporting_quote and signal.supporting_quote in CHUNK

    def test_verbatim_quote_returns_source_characters(self):
        q = ground_quote(CHUNK, llm_quote="acme is  RAISING full-year\nguidance")
        assert q == "Acme is raising full-year guidance"

    def test_no_keywords_no_llm_uses_guidance_sentence(self):
        q = ground_quote("Revenue rose 3%. We expect fiscal 2026 revenue of $5 billion.")
        assert q == "We expect fiscal 2026 revenue of $5 billion."

    def test_table_rows_are_sentences(self):
        text = "Fiscal 2026 Outlook\nRevenue: FY26 $16.0B\nGross margin: FY26 46%"
        assert [text[a:b] for a, b in sentence_spans(text)][1] == "Revenue: FY26 $16.0B"

    def test_section_markers_never_quoted(self):
        text = "[SECTION: prepared_remarks]\n\nAcme reaffirms its outlook."
        assert ground_quote(text) == "Acme reaffirms its outlook."


class TestScopedNegation:
    def test_capex_negation_does_not_flag_revenue_raise(self):
        """The exact case from the smoke test: 'not raising capex' next to a revenue raise."""
        signal = triangulate_chunk(_chunk(), KW, FB, LLM_CASES["verbatim"])
        assert signal.direction == GuidanceDirection.RAISED
        assert signal.negation_flag is False

    def test_negation_in_the_quoted_sentence_is_flagged(self):
        text = "Revenue grew 10%. We are not raising guidance at this time."
        kw = {"matched": True, "direction": "raised", "confidence": 1.0, "phrases": ["raising guidance"]}
        signal = triangulate_chunk(_chunk(text), kw, FB, None)
        assert signal.supporting_quote == "We are not raising guidance at this time."
        assert signal.negation_flag is True

    def test_same_metric_in_another_sentence_is_flagged(self):
        text = "Acme raised its revenue outlook. However, we no longer expect revenue growth in Europe."
        assert negation_for_quote(text, "Acme raised its revenue outlook.") is True

    def test_different_metric_in_another_sentence_is_not_flagged(self):
        text = "Acme raised its revenue outlook. We are not raising the dividend."
        assert negation_for_quote(text, "Acme raised its revenue outlook.") is False

    def test_metric_free_negation_elsewhere_is_not_flagged(self):
        text = "Acme raised its revenue outlook. We did not change anything else."
        assert negation_for_quote(text, "Acme raised its revenue outlook.") is False

    def test_metric_detection(self):
        assert metrics_in("not raising our capex plan") == {"capex"}
        assert metrics_in("gross margin of 45%") == {"gross_margin"}
        assert {"revenue"} <= metrics_in("revenue of $16.0 billion")


class TestChunksAreSourceSlices:
    """Regression: chunks used to be decoded from uncased FinBERT tokens (lowercased, re-spaced),
    so no quote could ever match the filing text."""

    DOC = (
        "NVIDIA Corporation (NASDAQ: NVDA) reported revenue for the second quarter of fiscal 2027 of "
        "$96,221 million, up 18% from the previous quarter. Outlook for the third quarter of fiscal 2027: "
        "Revenue is expected to be $108.0 billion, plus or minus 2%. GAAP and non-GAAP gross margins are "
        "expected to be 74.0%, plus or minus 50 basis points.\n"
        "Revenue: Q2 FY27 $96,221 | Q1 FY27 $81,615 | Q2 FY26 $46,743\n"
    ) * 12

    def test_every_chunk_is_an_exact_slice_with_case_preserved(self):
        from ecis.preprocessing.chunker import chunk_text

        chunks = chunk_text(self.DOC, chunk_size=120, overlap=20)
        assert len(chunks) > 3
        for text, start, end in chunks:
            assert self.DOC[start:end] == text
            assert text in self.DOC
            assert not text[0].isspace() and not text[-1].isspace()
        assert any("$96,221" in t and "NVIDIA" in t for t, _, _ in chunks)

    def test_chunks_overlap_and_cover_the_document(self):
        from ecis.preprocessing.chunker import chunk_text

        chunks = chunk_text(self.DOC, chunk_size=120, overlap=20)
        assert chunks[0][1] == 0 and chunks[-1][2] == len(self.DOC.rstrip())
        for (_, _, end_prev), (_, start_next, _) in zip(chunks, chunks[1:]):
            # whole-sentence overlap, or chunks that touch with only whitespace between
            assert start_next < end_prev or self.DOC[end_prev:start_next].strip() == ""

    def test_signal_quotes_are_substrings_of_the_source_document(self):
        from ecis.preprocessing.chunker import chunk_text

        for text, start, end in chunk_text(self.DOC, chunk_size=120, overlap=20):
            kw = {"matched": True, "direction": "maintained", "confidence": 1.0, "phrases": ["expected to be"]}
            sig = triangulate_chunk(_chunk(text), kw, FB, {"direction": "maintained", "confidence": 0.8,
                                                           "supporting_quote": "revenue is expected to be $108.0 billion"})
            if sig:
                assert sig.supporting_quote in self.DOC, sig.supporting_quote


class TestSentenceAwareChunking:
    PROSE = (
        "NVIDIA's outlook for the third quarter of fiscal 2027 is as follows: "
        "Revenue is expected to be $108.0 billion, plus or minus 2%. "
        "NVIDIA is not assuming any Data Center compute revenue from China in its outlook. "
        "GAAP and non-GAAP gross margins are expected to be between 71.0% and 72.0%. "
        "GAAP and non-GAAP operating expenses are expected to be approximately $11.0 billion and $10.7 billion, respectively. "
        "Acme Inc. and U.S. operations grew 4.5% vs. last year. "
    )
    TABLE = "\n".join(f"Segment {i}: Q2 FY27 ${i},221 | Q1 FY27 ${i},615 | Q2 FY26 ${i},743 | Q/Q 18% | Y/Y 106%" for i in range(40))
    DOC = (PROSE * 6) + "\n" + TABLE + "\n" + (PROSE * 3)

    def _chunks(self, size=80, overlap=20):
        from ecis.preprocessing.chunker import chunk_text
        return chunk_text(self.DOC, chunk_size=size, overlap=overlap)

    def test_no_chunk_starts_or_ends_mid_sentence_or_mid_number(self):
        from ecis.preprocessing.units import unit_spans

        starts = {a for a, _ in unit_spans(self.DOC)}
        ends = {b for _, b in unit_spans(self.DOC)}
        chunks = self._chunks()
        assert len(chunks) > 5
        for text, a, b in chunks:
            assert a in starts and b in ends, text[:60]
            assert not text.startswith(("0 billion", "0%", "2%", "billion")), text[:40]

    def test_numbers_and_sentences_stay_whole(self):
        joined = [t for t, _, _ in self._chunks()]
        key = "Revenue is expected to be $108.0 billion, plus or minus 2%."
        assert any(key in t for t in joined)
        for t in joined:
            for frag in ("$108.", "71.0% and", "$11.0 billion and"):
                if frag in t:
                    assert {"$108.": "$108.0 billion", "71.0% and": "71.0% and 72.0%",
                            "$11.0 billion and": "$11.0 billion and $10.7 billion"}[frag] in t

    def test_table_rows_never_split(self):
        rows = self.TABLE.split("\n")
        for t, _, _ in self._chunks():
            for line in t.split("\n"):
                if line.startswith("Segment"):
                    assert line in rows

    def test_abbreviations_do_not_break_sentences(self):
        from ecis.preprocessing.units import unit_spans

        text = "Acme Inc. and U.S. operations grew 4.5% vs. last year. Next sentence."
        units = [text[a:b] for a, b in unit_spans(text)]
        assert units == ["Acme Inc. and U.S. operations grew 4.5% vs. last year.", "Next sentence."]

    def test_short_text_is_one_chunk(self):
        from ecis.preprocessing.chunker import chunk_text

        assert chunk_text("Revenue is expected to be $108.0 billion.") == [
            ("Revenue is expected to be $108.0 billion.", 0, 41)]


class TestEvidenceGate:
    """D11: a chunk becomes a signal only with LLM-found guidance, or confident keyword+FinBERT agreement."""

    def test_llm_none_writes_no_signal_even_if_fast_pass_agrees(self):
        fb = {"direction": GuidanceDirection.RAISED, "confidence": 0.95}
        assert triangulate_chunk(_chunk(), KW, fb, {"direction": "none", "confidence": 0.0}) is None

    def test_llm_rejected_by_verification_writes_no_signal(self):
        llm = dict(LLM_CASES["verbatim"], verification_status="rejected")
        assert triangulate_chunk(_chunk(), KW, FB, llm) is None

    def test_llm_found_guidance_writes_signal(self):
        assert triangulate_chunk(_chunk(), None, None, LLM_CASES["verbatim"]) is not None

    def test_fast_pass_only_needs_agreement_and_high_confidence(self):
        strong = {"direction": GuidanceDirection.RAISED, "confidence": 0.9}
        weak = {"direction": GuidanceDirection.RAISED, "confidence": 0.6}
        other = {"direction": GuidanceDirection.LOWERED, "confidence": 0.95}
        assert triangulate_chunk(_chunk(), KW, strong, None) is not None
        assert triangulate_chunk(_chunk(), KW, weak, None) is None
        assert triangulate_chunk(_chunk(), KW, other, None) is None
        assert triangulate_chunk(_chunk(), None, strong, None) is None   # FinBERT alone
        assert triangulate_chunk(_chunk(), KW, None, None) is None       # keyword alone

    def test_finbert_neutral_is_not_a_guidance_direction(self):
        from ecis.readers import finbert_reader

        assert "neutral" not in finbert_reader._DIRECTION_MAP
