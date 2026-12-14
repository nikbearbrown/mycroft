import json
import subprocess
import sys
from pathlib import Path

import pytest

from gateway.adapters.fake import FakeAdapter
from gateway.client import GatewayClient
from gateway.gateway import Gateway
from gateway.logbook import Logbook
from gateway.policy import Policy
from gateway.prices import PriceTable
from gateway.recipe import run
from gateway.tiers import TierConfig

GOOD_ANSWER = json.dumps({"ticker": "FXA", "company": "Alpha Fixture Co",
                          "resolve_id": "CONTRA-FXA-1", "flags": [{"flag_id": "1"}]})

HANDOFF = {
    "action": "llm_review_of_flags",
    "llm_needed": True,
    "live_call_performed": False,
    "model_named_by_original": "llama-3.3-70b-versatile",
    "payload": {"max_tokens": 2000,
                "messages": [{"role": "system", "content": "You are an analyst."},
                             {"role": "user", "content": "Flagged: X and not X."}]},
}

PLAIN = {"task_type": "sentiment_classification",
         "text": "Fake Industries beats estimates and raises guidance."}


def fake_gateway(log_path, *answers):
    """The shipped policy and prices, with a scripted adapter in place of Groq."""
    tiers = TierConfig.load()
    policy = Policy.load(tiers)
    prices = PriceTable.load()
    groq = FakeAdapter(provider="groq")
    for answer in answers:
        groq.queue_response(answer)
    client = GatewayClient(logbook=Logbook(log_path, prices),
                           adapters={"groq": groq}, tiers=tiers.as_client_map(),
                           policy_version=policy.version, clock=lambda: 0.0)
    gateway = Gateway(client=client, policy=policy, tiers=tiers, caller="test")
    return gateway, groq


# -- the gate ------------------------------------------------------------

def test_without_approval_nothing_is_called(log_path):
    """Every converted node in this repo waits for Gate 5, and so does this."""
    gateway, groq = fake_gateway(log_path, GOOD_ANSWER)

    result, code = run(HANDOFF, gateway=gateway)

    assert code == 0
    assert result["status"] == "gateway_plan"
    assert result["live_call_performed"] is False
    assert result["review_required"] is True
    assert "Gate 5" in result["approval"]
    assert groq.calls == []


def test_approval_is_a_flag_a_person_types_not_a_default(log_path):
    gateway, groq = fake_gateway(log_path, GOOD_ANSWER)

    run(HANDOFF, gateway=gateway)
    assert groq.calls == []

    run(HANDOFF, approved=True, gateway=gateway)
    assert len(groq.calls) == 1


# -- what it accepts -----------------------------------------------------

def test_a_recipes_handoff_artifact_is_recognised():
    result, code = run(HANDOFF)

    assert code == 0
    assert result["task_type"] == "contradiction_report"
    assert result["tier"] == "cheap"


def test_a_plain_task_payload_is_accepted():
    """Not every caller has a handoff artifact to hand."""
    result, code = run(PLAIN)

    assert code == 0
    assert result["task_type"] == "sentiment_classification"


def test_input_that_is_neither_is_refused_not_guessed():
    result, code = run({"some": "json"})

    assert code == 1
    assert result["status"] == "refused"
    assert "task_type" in result["reason"]


def test_an_unknown_task_type_is_refused():
    result, code = run({"task_type": "nobody_defined_this", "text": "x"})

    assert code == 1
    assert result["status"] == "refused"


# -- the envelope --------------------------------------------------------

def test_the_result_matches_the_shape_other_nodes_emit():
    """A recipe's downstream steps read these fields; they are the contract."""
    result, _ = run(HANDOFF, workflow="contradiction-detection-agent")

    for key in ("workflow", "node", "classification", "generated_at", "input",
                "status", "live_call_performed", "review_required"):
        assert key in result, key
    assert result["workflow"] == "contradiction-detection-agent"
    assert result["classification"] == "tool"


def test_the_plan_carries_its_own_provenance():
    result, _ = run(HANDOFF)

    assert result["policy_version"] and result["prices_version"]
    assert result["cost_ceiling_usd"] > 0
    assert "contradiction_report" in result["routing_reason"]


def test_the_plan_uses_the_measured_budget_not_the_tier_default():
    """2000 for contradiction_report, from the 2026-12-14 uncensored run."""
    result, _ = run(HANDOFF)
    assert result["max_tokens"] == 2000


def test_an_unpriceable_named_model_is_reported_in_the_plan():
    notes = " ".join(run(HANDOFF)[0]["notes"])
    assert "Enterprise" in notes


# -- serving -------------------------------------------------------------

def test_a_served_call_reports_cost_tier_and_check(log_path):
    gateway, _ = fake_gateway(log_path, GOOD_ANSWER)

    result, code = run(HANDOFF, approved=True, gateway=gateway)

    assert code == 0
    assert result["status"] == "served"
    assert result["live_call_performed"] is True
    assert result["review_required"] is False
    assert result["check"]["passed"] is True
    assert result["tier"] == "cheap"
    assert result["cost_usd"] > 0
    assert result["request_id"]
    assert json.loads(result["answer"])["ticker"] == "FXA"


def test_a_failed_check_is_not_a_failed_step(log_path):
    """The call happened and is recorded. Whether the answer is usable is a
    human's call, so the step succeeds and asks for review."""
    gateway, groq = fake_gateway(log_path, "{}", "{}")

    result, code = run(HANDOFF, approved=True, gateway=gateway)

    assert code == 0
    assert result["status"] == "served_check_failed"
    assert result["review_required"] is True
    assert result["check"]["passed"] is False
    assert result["check"]["reason"] == "missing_keys"
    assert result["escalated"] is True  # cheap failed, mid was tried once


def test_approval_without_a_key_refuses_before_calling():
    result, code = run(HANDOFF, approved=True, api_key=None)

    assert code == 1
    assert result["status"] == "refused"
    assert "GROQ_API_KEY" in result["reason"]


# -- the hyphenated entry point ------------------------------------------

def test_the_step_script_runs_and_prints_json(tmp_path):
    """gateway-serve.py cannot be imported -- its name has a hyphen, like the
    101 scripts Sprint 1 found unimportable. So it is exercised as a recipe
    would run it: as a subprocess that prints JSON."""
    repo = Path(__file__).resolve().parents[3]
    script = repo / "scripts" / "tools" / "gateway-serve.py"

    done = subprocess.run(
        [sys.executable, str(script), "--input", json.dumps(PLAIN),
         "--workflow", "test-recipe"],
        capture_output=True, text=True, cwd=repo)

    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout)
    assert result["status"] == "gateway_plan"
    assert result["live_call_performed"] is False
    assert result["workflow"] == "test-recipe"