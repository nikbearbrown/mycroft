"""The contradiction_report answer key: what it checks, and what it cannot.

This task type ran live in Sprints 14 and 16 with no fixtures at all, so every
pass rate those sprints compared came from `required_keys` -- a check that asks
whether four fields are present and nothing about what is in them. The tier
recommendation turns on those rates. These tests pin what the new key adds and,
just as deliberately, the one thing it still cannot see.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from gateway import validators
from gateway.bench import fixtures as fx
from gateway.bench.grading import grade_answer
from gateway.policy import Policy
from gateway.tiers import TierConfig

PENDING = fx.FIXTURES_DIR / "pending"
REPO = Path(__file__).resolve().parents[3]
SRC = REPO / "logs/contradiction-detection-agent/runs/sample-001-clean/llm-handoff"
GENERATOR = REPO / "scripts/gateway/bench/make_report_fixtures.py"

HEADER = re.compile(r"^TICKER:\s*(\S+)\s*\|\s*COMPANY:\s*(.+?)\s*\|"
                    r"\s*RESOLVE_ID:\s*(\S+)\s*$")


@pytest.fixture
def policy():
    return Policy.load(TierConfig.load())


@pytest.fixture
def drafts():
    return fx.load(PENDING)


def test_the_draft_set_conforms_to_the_real_contract(policy, drafts):
    assert len(drafts) == 11
    fx.validate(drafts, policy)
    assert {d["task_type"] for d in drafts} == {"contradiction_report"}
    assert {d["provenance"] for d in drafts} == {"real"}


def test_every_draft_is_unreviewed_and_carries_no_tier(drafts):
    """The human gate. A machine may derive these; it may not label them."""
    assert all(d["labeled_by"] == fx.UNREVIEWED for d in drafts)
    assert all(d["expected_tier"] is None for d in drafts)


def test_freeze_refuses_the_draft_set(policy, drafts):
    with pytest.raises(fx.NotReviewed):
        fx.freeze(fx.validate(drafts, policy), policy, PENDING)


def test_pending_is_invisible_to_the_frozen_set(policy):
    """Structural, and load-bearing.

    If `load()` ever globbed recursively, these eleven untiered drafts would
    join a benchmark run, where run.py scores agreement as
    routed_tier == expected_tier -- and null never equals a tier. Eleven
    silent disagreements. This test fails before that can happen.
    """
    frozen = fx.load()
    assert not any(f["task_type"] == "contradiction_report" for f in frozen)
    manifest = json.loads(fx.MANIFEST_PATH.read_text(encoding="utf-8"))
    assert fx.check_manifest(manifest) == []


def test_identity_values_are_the_ones_the_request_actually_carried(drafts):
    """Provenance (P3): re-derive every key field from its named source."""
    for draft in drafts:
        source = REPO / draft["source"]
        assert source.is_file(), draft["source"]
        payload = json.loads(source.read_text(encoding="utf-8"))["payload"]
        user = next(m["content"] for m in payload["messages"]
                    if m["role"] == "user")
        ticker, company, resolve_id = HEADER.match(user.splitlines()[0]).groups()

        values = draft["expected"]["values"]
        assert values["ticker"] == [ticker]
        assert values["company"] == [company]
        assert values["resolve_id"] == [resolve_id]
        assert draft["input"] == user


def test_the_source_text_survived_with_its_em_dashes(drafts):
    """Read with the wrong codepage these become mojibake, and freezing is
    forever. One flag line per request carries an em-dash."""
    assert all("\u2014" in d["input"] for d in drafts)
    assert not any("\u00e2\u20ac" in d["input"] for d in drafts)


def _report(ticker, company, resolve_id, pattern="Sentiment vs Guidance Direction"):
    return json.dumps({
        "ticker": ticker, "company": company, "resolve_id": resolve_id,
        "flags": [{"pattern": pattern, "relevance": 7,
                   "memo": "Guidance weakened while coverage stayed positive."}],
    })


def _both(expected, text):
    """What the free check says, and what the answer key says."""
    checked = validators.check("required_keys", text, tokens_out=300,
                               max_tokens=2000,
                               required_keys=expected["required_keys"])
    return checked, grade_answer(expected, checked, text)


def test_a_report_about_another_company_passes_the_check_sprints_14_and_16_used(drafts):
    """The whole reason this fixture set exists."""
    expected = drafts[0]["expected"]
    assert expected["values"]["ticker"] == ["FXA"]

    checked, graded = _both(expected, _report(
        "FXD", "Delta Fixture Co", "CONTRA-FXD-20260930-001"))

    assert checked["passed"] is True          # four keys present: usable
    assert graded["correct"] is False         # about the wrong company: wrong
    assert graded["wrong_fields"] == ["company", "resolve_id", "ticker"]


def test_the_right_report_passes_both(drafts):
    expected = drafts[0]["expected"]
    checked, graded = _both(expected, _report(
        "FXA", "Alpha Fixture Co", "CONTRA-FXA-20260930-001"))
    assert checked["passed"] is True
    assert graded["correct"] is True
    assert graded["wrong_fields"] == []


def test_without_acceptable_values_the_key_refuses_to_grade(drafts):
    """Every other json fixture is in this state, and says so out loud."""
    bare = {"required_keys": drafts[0]["expected"]["required_keys"]}
    graded = grade_answer(bare, {"passed": True}, _report(
        "FXA", "Alpha Fixture Co", "CONTRA-FXA-20260930-001"))
    assert graded["graded"] is False
    assert "invented" in graded["reason"]


def _flag_patterns(draft):
    """The flagged pattern names. Lives in one place so a shape change
    breaks one helper, not five assertions -- which is how Sprint 18 found
    test_difficulty_tracks_flag_count reading `len()` of a dict."""
    return draft["expected"]["values"]["flags"]["all"]


def test_the_key_requires_every_flag_on_a_two_flag_request(drafts):
    """Sprint 18. Until 2026-12-27 this asserted the opposite.

    `value_matches` was any-of, so a report answering one of FXC's two
    flagged contradictions and saying nothing about the other contained an
    accepted value and graded correct. A wrong value argues with the key. A
    missing one is silent, which is why it survived a sprint.
    """
    two = [d for d in drafts if len(_flag_patterns(d)) == 2]
    assert len(two) == 2, "FXC and FXP each carry two flags"

    draft = two[0]
    values = draft["expected"]["values"]
    patterns = _flag_patterns(draft)

    def report(answered):
        return json.dumps({
            "ticker": values["ticker"][0], "company": values["company"][0],
            "resolve_id": values["resolve_id"][0],
            "flags": [{"pattern": p, "relevance": 6, "memo": "Answered."}
                      for p in answered],
        })

    checked, graded = _both(draft["expected"], report(patterns[:1]))
    assert checked["passed"] is True, "half an answer is still well-formed"
    assert graded["correct"] is False
    assert graded["wrong_fields"] == ["flags"]

    checked, graded = _both(draft["expected"], report(patterns))
    assert graded["correct"] is True
    assert graded["wrong_fields"] == []


def test_a_single_flag_request_is_unaffected_by_all_of(drafts):
    one = [d for d in drafts if len(_flag_patterns(d)) == 1][0]
    values = one["expected"]["values"]
    text = json.dumps({
        "ticker": values["ticker"][0], "company": values["company"][0],
        "resolve_id": values["resolve_id"][0],
        "flags": [{"pattern": _flag_patterns(one)[0], "relevance": 5,
                   "memo": "Answered."}],
    })
    _, graded = _both(one["expected"], text)
    assert graded["correct"] is True


def test_any_of_still_governs_the_frozen_extraction_fixtures(policy):
    """The regression that matters most.

    `value_matches` serves two fixture files. extract-001 lists seven
    synonyms for `direction` -- up, above, higher, raise, raised, increase,
    increased -- and a model says exactly one of them. Any-of is not a bug
    there; it is the point. Had Sprint 18 made all-of the default rather
    than opt-in, all four of these frozen fixtures would have begun failing
    and Sprint 5's published baseline would have been re-graded in silence.

    Each fixture is answered with ONE accepted value per field. All four
    must still grade correct.
    """
    frozen = [f for f in fx.validate(fx.load(), policy)
              if f["task_type"] == "structured_extraction"]
    assert len(frozen) == 4

    for fixture in frozen:
        values = fixture["expected"]["values"]
        assert all(isinstance(v, list) for v in values.values()), (
            f"{fixture['id']}: a frozen fixture changed shape")
        text = json.dumps({field: accepted[0]
                           for field, accepted in values.items()})
        _, graded = _both(fixture["expected"], text)
        assert graded["correct"] is True, (
            f"{fixture['id']} no longer grades correct on one accepted "
            f"value per field: {graded.get('wrong_fields')}")


def test_difficulty_tracks_flag_count_until_a_human_says_otherwise(drafts):
    for draft in drafts:
        flags = len(_flag_patterns(draft))
        assert draft["difficulty"] == ("easy" if flags == 1 else "hard")


def test_the_generator_reproduces_the_file_exactly(drafts):
    """The key is derived, so it can be re-derived and compared."""
    before = (PENDING / "contradiction_report.jsonl").read_bytes()
    subprocess.run([sys.executable, "-I", str(GENERATOR)],
                   cwd=REPO, check=True, capture_output=True)
    assert (PENDING / "contradiction_report.jsonl").read_bytes() == before
