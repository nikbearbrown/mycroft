"""Serve a recipe's LLM call through the gateway, or plan it.

The logic behind `scripts/tools/gateway-serve.py`. It lives here, with an
importable name, because a file called `gateway-serve.py` cannot be imported
and therefore cannot be unit tested -- the defect Sprint 1 recorded about 101
scripts under scripts/tools|gigo|ingest (FINDINGS section 3). The tool keeps
the hyphenated name this repository's step scripts use; the thinking lives in
a module.

Gate 5 is respected, not bypassed. Every converted node in this repository
emits `live_call_performed: false` and waits for a human to approve, and so
does this one until `approved=True`. A gate is a hard stop (SNICKERDOODLE P4),
so approval is something a person types, never a default.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from gateway.adapters.base import ProviderError
from gateway.adapters.groq import GroqAdapter
from gateway.client import GatewayClient
from gateway.gateway import Gateway
from gateway.handoff import HandoffError, prepare
from gateway.logbook import Logbook
from gateway.policy import Policy, UnknownTaskType
from gateway.prices import PriceTable, UnknownModelPrice
from gateway.router import InputTooLarge, PinnedTask, budget_for, route
from gateway.tiers import TierConfig

NODE_NAME = "gateway-serve"
CLASSIFICATION = "tool"
LOG_DIR = Path("logs/gateway/runs")


def as_request(payload: Any, policy: Policy) -> dict[str, Any]:
    """Accept either a recipe's handoff artifact or a plain task payload."""
    if isinstance(payload, dict) and "llm_needed" in payload:
        request = prepare(payload, policy)
        request["text"] = request["prompt"]
        return request
    if isinstance(payload, dict) and payload.get("task_type"):
        rule = policy.rule_for(payload["task_type"])  # raises UnknownTaskType
        return {
            "task_type": payload["task_type"],
            "action": payload.get("action"),
            "prompt": payload.get("prompt"),
            "text": payload.get("text") or payload.get("prompt") or "",
            "required_keys": (payload.get("required_keys")
                              or rule.get("default_required_keys")),
            "context": payload.get("context"),
            "asked_max_tokens": payload.get("max_tokens"),
            "model_named": payload.get("model"),
        }
    raise HandoffError(
        "input is neither an llm-handoff artifact (it would carry 'llm_needed') "
        "nor a payload naming a 'task_type'. Nothing is guessed here: a wrong "
        "task type routes real work by coincidence, which rejected a good "
        "answer on 2026-11-29.")


def envelope(payload: Any, workflow: str,
             task_type: str | None = None) -> dict[str, Any]:
    """The same shape every other converted node in this repo emits."""
    result = {
        "workflow": workflow,
        "node": NODE_NAME,
        "classification": CLASSIFICATION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input": payload,
    }
    if task_type:
        result["task_type"] = task_type
    return result


def refusal(reason: str) -> dict[str, Any]:
    return {"status": "refused", "live_call_performed": False,
            "review_required": True, "reason": reason}


def plan_only(request: dict[str, Any], *, policy: Policy, tiers: TierConfig,
              prices: PriceTable, tier: str | None = None,
              max_tokens: int | None = None) -> dict[str, Any]:
    """What would happen if this were approved. Calls nothing."""
    text = request.get("text") or request["prompt"] or ""
    decision = route(task_type=request["task_type"], text=text,
                     policy=policy, tiers=tiers)
    rule = policy.rule_for(request["task_type"])
    chosen = tier or decision.tier
    budget = max_tokens or (budget_for(rule, chosen, policy) if tier
                            else decision.max_tokens)
    spec = tiers.spec(chosen)

    notes: list[str] = []
    named = request.get("model_named")
    if named:
        try:
            prices.rates("groq", named)
        except UnknownModelPrice as exc:
            notes.append(str(exc))
    asked = request.get("asked_max_tokens")
    if isinstance(asked, int) and asked > budget:
        notes.append(f"asks for {asked} output tokens; this run allows {budget}")

    return {
        "status": "gateway_plan",
        "live_call_performed": False,
        "review_required": True,
        "approval": "re-run with --approved once Gate 5 has cleared",
        "tier": chosen,
        "model": f"{spec['provider']}:{spec['model']}",
        "max_tokens": budget,
        "routing_reason": decision.explanation,
        "cost_ceiling_usd": prices.cost_usd(spec["provider"], spec["model"],
                                            len(text), budget),
        "policy_version": policy.version,
        "prices_version": prices.version,
        "notes": notes,
    }


def serve(request: dict[str, Any], *, gateway: Gateway, policy: Policy,
          prices: PriceTable, max_tokens: int | None = None,
          log_path: Path | None = None) -> dict[str, Any]:
    """Make the call. The caller has already decided the gate is cleared."""
    text = request.get("text") or request["prompt"] or ""
    result = gateway.handle(task_type=request["task_type"], text=text,
                            prompt=request.get("prompt"),
                            context=request.get("context"),
                            required_keys=request.get("required_keys"),
                            max_tokens=max_tokens)

    final = result.records[-1] if result.records else {}
    checked = final.get("validator_result") or {}
    return {
        # A failed check is not a failed step: the call happened and is
        # recorded. Whether the answer is usable is the reader's judgment.
        "status": "served" if result.passed else "served_check_failed",
        "live_call_performed": True,
        "review_required": not result.passed,
        "tier": result.final_tier,
        "model": f"{final.get('provider')}:{final.get('model')}",
        "escalated": result.escalated,
        "attempts": result.attempts,
        "tokens_in": final.get("tokens_in"),
        "tokens_out": final.get("tokens_out"),
        "cost_usd": result.total_cost_usd,
        "latency_ms": result.total_latency_ms,
        "check": {"passed": result.passed,
                  "validator": checked.get("validator"),
                  "reason": checked.get("reason", "")},
        "request_id": result.request_id,
        "policy_version": policy.version,
        "prices_version": prices.version,
        "logbook": str(log_path) if log_path else None,
        "error": result.error,
        "answer": result.text,
    }


def build_gateway(api_key: str, *, policy: Policy, tiers: TierConfig,
                  prices: PriceTable, log_path: Path) -> Gateway:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    client = GatewayClient(logbook=Logbook(log_path, prices),
                           adapters={"groq": GroqAdapter(api_key=api_key)},
                           tiers=tiers.as_client_map(),
                           policy_version=policy.version)
    return Gateway(client=client, policy=policy, tiers=tiers,
                   caller="gateway-serve.py")


def run(payload: Any, *, approved: bool = False, tier: str | None = None,
        max_tokens: int | None = None, workflow: str = "unnamed",
        api_key: str | None = None, policy: Policy | None = None,
        tiers: TierConfig | None = None, prices: PriceTable | None = None,
        gateway: Gateway | None = None,
        log_path: Path | None = None) -> tuple[dict[str, Any], int]:
    """One step run. Returns the node result and the exit code."""
    tiers = tiers or TierConfig.load()
    policy = policy or Policy.load(tiers)
    prices = prices or PriceTable.load()

    try:
        request = as_request(payload, policy)
    except (HandoffError, UnknownTaskType) as exc:
        return {**envelope(payload, workflow), **refusal(str(exc))}, 1

    result = envelope(payload, workflow, request["task_type"])

    try:
        if not approved:
            result.update(plan_only(request, policy=policy, tiers=tiers,
                                    prices=prices, tier=tier,
                                    max_tokens=max_tokens))
            return result, 0

        if gateway is None:
            if not api_key:
                result.update(refusal("GROQ_API_KEY is not set"))
                return result, 1
            log_path = log_path or (
                LOG_DIR / f"{datetime.now().strftime('%Y-%m-%dT%H%M%S')}-recipe.jsonl")
            gateway = build_gateway(api_key, policy=policy, tiers=tiers,
                                    prices=prices, log_path=log_path)

        result.update(serve(request, gateway=gateway, policy=policy,
                            prices=prices, max_tokens=max_tokens,
                            log_path=log_path))
    except (PinnedTask, InputTooLarge, UnknownModelPrice) as exc:
        result.update(refusal(str(exc)))
        return result, 1
    except ProviderError as exc:
        result.update({"status": "provider_error", "live_call_performed": True,
                       "review_required": True, "reason": str(exc)})
        return result, 1

    return result, 0