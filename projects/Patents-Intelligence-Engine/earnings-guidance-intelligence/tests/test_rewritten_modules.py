"""Unit tests for the rewritten extraction helpers: negation, keyword density, duplicates."""

import pytest

from ecis.extraction.duplicate_transcripts import check_and_register, transcript_hash
from ecis.extraction.keyword_density import (
    density_from_keyword_result,
    density_multiplier,
    keyword_density,
)
from ecis.extraction.negation import find_negations, has_negation


class TestNegation:
    @pytest.mark.parametrize(
        "text",
        [
            "We are not raising guidance at this time.",
            "We are not raising our full-year outlook despite the strong quarter.",
            "We no longer expect revenue growth in the second half.",
            "The company no longer anticipates margin expansion in fiscal 2025.",
            "The company is withdrawing its full-year guidance due to uncertainty.",
            "We have withdrawn our fiscal 2025 outlook.",
            "Acme withdrew guidance for the remainder of the year.",
            "We are suspending our financial outlook.",
            "We won't lower our targets.",
            "Management did not change its guidance.",
            "We will not be providing guidance for the fourth quarter.",
            "The company isn't updating its outlook.",
        ],
    )
    def test_flags_negated_or_withdrawn_guidance(self, text):
        assert has_negation(text), text
        assert find_negations(text)

    @pytest.mark.parametrize(
        "text",
        [
            "We reaffirm our full-year guidance.",
            "The company reaffirmed its fiscal 2025 outlook.",
            "We are reiterating our revenue guidance of $4.1 billion to $4.3 billion.",
            "We are raising guidance for the year.",
            "We maintain our outlook for adjusted EPS.",
            "Revenue grew 12% year over year.",
            "",
        ],
    )
    def test_does_not_flag_affirmations_or_plain_statements(self, text):
        assert not has_negation(text), find_negations(text)

    def test_unrelated_negation_is_not_flagged(self):
        assert not has_negation("This was not a one-time item; demand remained healthy.")


class TestKeywordDensity:
    def test_zero_matches_is_zero(self):
        assert keyword_density("We are raising guidance.", 0) == 0.0

    def test_empty_text_is_zero(self):
        assert keyword_density("", 3) == 0.0

    def test_saturates_at_one(self):
        assert keyword_density("raising guidance", 5) == 1.0

    def test_scales_with_length(self):
        text = " ".join(["word"] * 300)
        assert keyword_density(text, 1) == pytest.approx(0.3333, abs=1e-3)
        assert keyword_density(text, 3) == 1.0

    def test_bounded(self):
        for n in range(0, 20):
            d = keyword_density("some words here " * 10, n)
            assert 0.0 <= d <= 1.0

    def test_from_keyword_result_uses_match_count(self):
        chunk = {"text": " ".join(["word"] * 200)}
        assert density_from_keyword_result(chunk, {"matched": True, "match_count": 1}) == pytest.approx(0.5)

    def test_from_keyword_result_falls_back_to_phrases(self):
        chunk = {"text": " ".join(["word"] * 200)}
        kw = {"matched": True, "phrases": ["raising guidance"]}
        assert density_from_keyword_result(chunk, kw) == pytest.approx(0.5)

    def test_from_unmatched_result_is_zero(self):
        assert density_from_keyword_result({"text": "x"}, {"matched": False}) == 0.0
        assert density_from_keyword_result({"text": "x"}, None) == 0.0

    def test_multiplier_range(self):
        assert density_multiplier(0.0, 0.7) == pytest.approx(0.7)
        assert density_multiplier(1.0, 0.7) == pytest.approx(1.0)
        assert density_multiplier(0.5, 0.7) == pytest.approx(0.85)

    def test_multiplier_clamps_inputs(self):
        assert density_multiplier(5.0, 0.7) == pytest.approx(1.0)
        assert density_multiplier(-1.0, 0.7) == pytest.approx(0.7)
        assert density_multiplier(0.5, 2.0) == pytest.approx(1.0)


class TestDuplicateTranscripts:
    @pytest.fixture(autouse=True)
    def _db(self, tmp_path, monkeypatch):
        from ecis.config.settings import settings
        from ecis.db.init_db import init_all

        monkeypatch.setattr(settings, "db_dir", tmp_path)
        init_all()

    def test_first_file_is_not_duplicate(self):
        _, original = check_and_register("acme", "Revenue rose 10%.", "/a/ex99.htm")
        assert original is None

    def test_same_content_other_path_is_duplicate(self):
        check_and_register("ACME", "Revenue rose 10%.", "/a/ex99.htm")
        _, original = check_and_register("ACME", "Revenue  rose\n10%.", "/b/ex99-amended.htm")
        assert original == "/a/ex99.htm"

    def test_same_path_reprocessed_is_not_duplicate(self):
        check_and_register("ACME", "Revenue rose 10%.", "/a/ex99.htm")
        _, original = check_and_register("ACME", "Revenue rose 10%.", "/a/ex99.htm")
        assert original is None

    def test_other_ticker_is_not_duplicate(self):
        check_and_register("ACME", "Revenue rose 10%.", "/a/ex99.htm")
        _, original = check_and_register("OTHER", "Revenue rose 10%.", "/c/ex99.htm")
        assert original is None

    def test_empty_text_never_duplicate(self):
        check_and_register("ACME", "", "/a/empty.htm")
        _, original = check_and_register("ACME", "   ", "/b/empty.htm")
        assert original is None

    def test_hash_ignores_case_and_whitespace(self):
        assert transcript_hash("Revenue  Rose\n10%") == transcript_hash("revenue rose 10%")
