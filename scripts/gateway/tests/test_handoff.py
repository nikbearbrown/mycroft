import json

import pytest

from gateway.adapters.fake import FakeAdapter
from gateway.client import GatewayClient
from gateway.gateway import Gateway
from gateway.handoff import HandoffError, action_map, plan, prepare, read_handoff
from gateway.logbook import Logbook
from gateway.policy import Policy
from gateway.prices import PriceTable
from gateway.tiers import TierConfig

HANDOFF = {
    "action": "llm_review_of_flags",
    "llm_needed": True,
    "live_call_performed": False,
    "model_named_by_original": "llama-3.3-70b-versatile",
    "payload": {"max_tokens": 2000,
                "messages": [{"role": "system", "content": "You are an analyst."},
                             {"role": "user", "content": "Flagged: X and not X."}]},
}


@pytest.fixture
def shipped():
    return Policy.load(TierConfig.load())


@pytest.fixture
def config(shipped):
    return {"policy": shipped, "tiers": TierConfig.load(), "prices": PriceTable.load()}


def write(tmp_path, data=None, name="FXA.json"):
    path = tmp_path / name
    path.write_text(json.dumps(data if data is not None else HANDOFF),
                    encoding="utf-8")
    return path


# -- reading the recipe's artifact ---------------------------------------

def test_a_handoff_artifact_is_read(tmp_path):
    assert read_handoff(write(tmp_path))["action"] == "llm_review_of_flags"


def test_a_file_that_is_not_a_handoff_is_refused(tmp_path):
    with pytest.raises(HandoffError):
        read_handoff(write(tmp_path, {"something": "else"}))


def test_the_action_map_comes_from_policy_not_from_a_table_here(shipped):
    """One home for the mapping, so it cannot drift from the task type."""
    assert action_map(shipped)["llm_review_of_flags"] == "contradiction_report"


def test_the_recipes_prompt_survives_intact(shipped):
    """The promise adoption rests on: we route it, we do not rewrite it."""
    request = prepare(HANDOFF, shipped)

    assert request["prompt"] == "You are an analyst.\nFlagged: X and not X."
    assert request["task_type"] == "contradiction_report"
    assert request["asked_max_tokens"] == 2000
    assert request["model_named"] == "llama-3.3-70b-versatile"


def test_the_required_keys_come_from_policy(shipped):
    """What the answer must carry is the task type's business, not the tool's."""
    assert prepare(HANDOFF, shipped)["required_keys"] == [
        "ticker", "company", "resolve_id", "flags"]


def test_an_unmapped_action_is_refused_not_guessed(shipped):
    with pytest.raises(HandoffError, match="no task type"):
        prepare({**HANDOFF, "action": "do_something_else"}, shipped)


def test_an_empty_payload_is_refused(shipped):
    """5 of the 16 real artifacts have nothing to send."""
    with pytest.raises(HandoffError, match="empty payload"):
        prepare({**HANDOFF, "payload": {}}, shipped)


# -- what would happen ----------------------------------------------------

def test_a_short_request_plans_onto_the_cheap_tier(config, shipped):
    p = plan(prepare(HANDOFF, shipped), **config)

    assert p["tier"] == "cheap"
    assert p["cost_ceiling_usd"] > 0


def test_the_budget_comes_from_the_measurement_not_the_tier(config, shipped):
    """2000 from Sprint 16's uncensored run -- not the tier's 512.

    It was 1024 until 2026-12-14. That number came from three observations,
    two of them cut off by the 512 ceiling then in force, and Sprint 14 found
    4 of 21 calls stopping at exactly 1024.
    """
    p = plan(prepare(HANDOFF, shipped), **config)

    assert p["max_tokens"] == 2000
    assert p["max_tokens"] > shipped.max_tokens("cheap")


def test_the_unpriceable_model_is_called_out_in_words(config, shipped):
    """A caller deciding whether to adopt needs the reason, not a refusal."""
    notes = " ".join(plan(prepare(HANDOFF, shipped), **config)["notes"])

    assert "cannot be priced" in notes
    assert "Enterprise" in notes


def test_a_priced_model_is_noted_differently(config, shipped):
    request = prepare({**HANDOFF, "model_named_by_original": "openai/gpt-oss-20b"},
                      shipped)
    notes = " ".join(plan(request, **config)["notes"])

    assert "which is priced" in notes
    assert "cannot be priced" not in notes


ASKS_MORE = {**HANDOFF, "payload": {**HANDOFF["payload"], "max_tokens": 4000}}


def test_the_budget_gap_is_stated_as_truncation_not_cost(config, shipped):
    """A caller asking for more than the budget is warned about the answer
    being cut off, not about the bill."""
    notes = " ".join(plan(prepare(ASKS_MORE, shipped), **config)["notes"])
    assert "truncated" in notes and "4000" in notes


def test_this_recipes_own_ask_no_longer_opens_a_gap(config, shipped):
    """What Sprint 16 bought. The recipe asked for 2000 from the start; policy
    allowed 512, then 1024, and warned every time that a longer answer would be
    truncated. Four of twenty-one calls then were. Since 0.5.0 the budget meets
    the ask, so there is nothing left to warn about."""
    p = plan(prepare(HANDOFF, shipped), **config)

    assert p["max_tokens"] == 2000
    assert not any("truncated" in n for n in p["notes"])


def test_raising_the_budget_removes_the_warning_and_raises_the_ceiling(config, shipped):
    """--max-tokens exists to measure what the work needs, not to guess."""
    at_policy = plan(prepare(ASKS_MORE, shipped), **config)
    at_4000 = plan(prepare(ASKS_MORE, shipped), max_tokens=4000, **config)

    assert at_4000["max_tokens"] == 4000
    assert at_4000["cost_ceiling_usd"] > at_policy["cost_ceiling_usd"]
    assert not any("truncated" in n for n in at_4000["notes"])


# -- the gateway honours a caller's prompt --------------------------------

def build(log_path, prices):
    tiers = TierConfig({"version": "t", "tiers": {
        name: {"provider": "groq", "model": model, "status": "evidenced",
               "evidence": "test", "context_limit": 131072, "capabilities": ["text"]}
        for name, model in (("cheap", "small"), ("mid", "large"))}})
    policy = Policy({
        "version": "p", "tier_order": ["cheap", "mid"],
        "max_tokens_by_tier": {"cheap": 512, "mid": 512},
        "task_types": {"contradiction_detection": {
            "description": "d", "output": "verdict",
            "labels": ["contradiction", "consistent", "insufficient_evidence"],
            "validator": "verdict_with_quote", "quality_check": "deterministic",
            "start_tier": "cheap", "escalate_to": "mid",
            "promote_above_chars": 100000, "evidence": ["x"]}}}, tiers)

    groq = FakeAdapter(provider="groq")
    client = GatewayClient(logbook=Logbook(log_path, prices),
                           adapters={"groq": groq}, tiers=tiers.as_client_map(),
                           policy_version="p", clock=lambda: 0.0)
    return Gateway(client=client, policy=policy, tiers=tiers, caller="test"), groq


def test_a_supplied_prompt_is_sent_verbatim(log_path, prices_v1):
    gateway, groq = build(log_path, prices_v1)
    groq.queue_response('{"verdict": "consistent"}')

    gateway.handle(task_type="contradiction_detection", text="A said X.",
                   prompt="THE RECIPE'S OWN WORDING")

    assert groq.calls[0]["prompt"] == "THE RECIPE'S OWN WORDING"


def test_without_a_supplied_prompt_the_gateway_builds_its_own(log_path, prices_v1):
    gateway, groq = build(log_path, prices_v1)
    groq.queue_response('{"verdict": "consistent"}')

    gateway.handle(task_type="contradiction_detection", text="A said X.")

    assert "A said X." in groq.calls[0]["prompt"]
    assert groq.calls[0]["prompt"] != "A said X."  # a template, not the raw input


def test_a_supplied_prompt_is_still_checked_and_retried(log_path, prices_v1):
    """Using the caller's words does not opt them out of the safety net."""
    gateway, groq = build(log_path, prices_v1)
    groq.queue_response("not json at all").queue_response('{"verdict": "consistent"}')

    result = gateway.handle(task_type="contradiction_detection", text="A said X.",
                            prompt="THE RECIPE'S OWN WORDING")

    assert result.escalated and result.passed
    assert [c["prompt"] for c in groq.calls] == ["THE RECIPE'S OWN WORDING"] * 2


def test_a_budget_override_reaches_both_attempts(log_path, prices_v1):
    """It reached the plan and not the call until 2026-11-29, so a measurement
    at 2,000 tokens quietly ran at 512 and truncated twice."""
    gateway, groq = build(log_path, prices_v1)
    groq.queue_response("not json").queue_response('{"verdict": "consistent"}')

    gateway.handle(task_type="contradiction_detection", text="A said X.",
                   prompt="x", max_tokens=1500)

    assert [c["max_tokens"] for c in groq.calls] == [1500, 1500]