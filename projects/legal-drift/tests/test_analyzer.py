import json
import re

import pytest

from legal_drift.analyzer import FALLBACK_BETA, AnalysisError, Analyzer, MissingCredentialsError
from legal_drift.config import Settings
from legal_drift.models import AnalysisResult, ChangeType, ClauseChange
from legal_drift.prompts import build_user_prompt

from conftest import FakeClient, make_assessment, make_response


def _changes(n: int) -> list[ClauseChange]:
    return [
        ClauseChange(
            change_id=f"c-{i:03d}",
            change_type=ChangeType.MODIFIED,
            old_section=f"{i} Old",
            new_section=f"{i} New",
            old_text="old text",
            new_text="new text",
            inline_diff="[-old-] {+new+} text",
        )
        for i in range(1, n + 1)
    ]


def _ids_in_request(kwargs: dict) -> list[str]:
    return re.findall(r'"change_id": "(c-\d+)"', kwargs["messages"][0]["content"])


def _answer_all(kwargs: dict):
    return make_response([make_assessment(i) for i in _ids_in_request(kwargs)])


def test_request_shape():
    client = FakeClient(_answer_all)
    Analyzer(Settings(model="claude-opus-5-5", effort="high"), client=client).assess(_changes(2))
    kw = client.calls[0]
    assert kw["model"] == "claude-opus-5-5"
    assert kw["output_format"] is AnalysisResult
    assert kw["output_config"] == {"effort": "high"}
    assert kw["thinking"] == {"type": "adaptive"}
    assert kw["betas"] == [FALLBACK_BETA]
    assert kw["fallbacks"] == "default"
    assert "senior commercial contracts lawyer" in kw["system"]


def test_returns_one_assessment_per_change_and_tracks_usage():
    client = FakeClient(_answer_all)
    analyzer = Analyzer(Settings(), client=client)
    results = analyzer.assess(_changes(3))
    assert set(results) == {"c-001", "c-002", "c-003"}
    assert analyzer.info.requests == 1
    assert analyzer.info.input_tokens == 100
    assert analyzer.info.served_by == ["claude-opus-5-5"]


def test_batches_by_batch_size():
    client = FakeClient(_answer_all)
    Analyzer(Settings(batch_size=2), client=client).assess(_changes(5))
    assert [len(_ids_in_request(c)) for c in client.calls] == [2, 2, 1]


def test_missing_ids_are_retried_once():
    def responder(kwargs):
        ids = _ids_in_request(kwargs)
        if len(ids) > 1:  # first call: drop the last id, add an unknown one and a duplicate
            return make_response(
                [make_assessment(i) for i in ids[:-1]]
                + [make_assessment("c-999"), make_assessment(ids[0], "high")]
            )
        return make_response([make_assessment(ids[0], "medium")])

    client = FakeClient(responder)
    results = Analyzer(Settings(), client=client).assess(_changes(3))
    assert len(client.calls) == 2
    assert _ids_in_request(client.calls[1]) == ["c-003"]
    assert set(results) == {"c-001", "c-002", "c-003"}
    assert results["c-001"].risk_level.value == "low"  # first answer wins over duplicate
    assert results["c-003"].risk_level.value == "medium"


def test_still_missing_after_retry_raises():
    client = FakeClient(lambda kw: make_response([]))
    with pytest.raises(AnalysisError, match="c-001"):
        Analyzer(Settings(), client=client).assess(_changes(1))


def test_refusal_raises():
    client = FakeClient(lambda kw: make_response(None, stop_reason="refusal"))
    with pytest.raises(AnalysisError, match="declined"):
        Analyzer(Settings(), client=client).assess(_changes(1))


def test_max_tokens_splits_the_batch():
    def responder(kwargs):
        ids = _ids_in_request(kwargs)
        if len(ids) > 2:
            return make_response(None, stop_reason="max_tokens")
        return make_response([make_assessment(i) for i in ids])

    client = FakeClient(responder)
    results = Analyzer(Settings(batch_size=4), client=client).assess(_changes(4))
    assert set(results) == {"c-001", "c-002", "c-003", "c-004"}
    assert [len(_ids_in_request(c)) for c in client.calls] == [4, 2, 2]


def test_unparseable_response_raises():
    client = FakeClient(lambda kw: make_response(None))
    with pytest.raises(AnalysisError, match="valid JSON"):
        Analyzer(Settings(), client=client).assess(_changes(1))


def test_user_prompt_wraps_changes_as_json():
    prompt = build_user_prompt(_changes(1))
    body = prompt.split("<changes>\n", 1)[1].rsplit("\n</changes>", 1)[0]
    items = json.loads(body)
    assert items[0]["change_id"] == "c-001"
    assert items[0]["inline_diff"] == "[-old-] {+new+} text"


def test_missing_credentials_gives_a_clear_error():
    def responder(kwargs):
        raise TypeError('"Could not resolve authentication method. Expected one of api_key..."')

    with pytest.raises(MissingCredentialsError, match="ANTHROPIC_API_KEY"):
        Analyzer(Settings(), client=FakeClient(responder)).assess(_changes(1))


def test_invalid_settings_rejected():
    with pytest.raises(ValueError, match="effort"):
        Settings(effort="extreme")
