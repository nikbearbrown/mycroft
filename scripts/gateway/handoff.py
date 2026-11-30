"""Serve a recipe's own prepared request through the gateway.

Sprint 13. `contradiction-detection-agent` has 16 requests written, reviewed
and waiting behind an approval gate. They name a model that cannot be priced
and ask for a budget four times what policy allowed, so they could not be
served as written (FINDINGS sections 14-16). This is the path they can take
instead, ready for whenever that gate clears.

What adoption costs the recipe, deliberately: nothing but the call site.

  - Its prompt is used verbatim. These prompts were written and reviewed by
    the people who own that work; requiring them to adopt the gateway's
    templates would make adoption a rewrite, and a rewrite needs its own
    review.
  - Its model choice is not honoured. That is the actual trade. The gateway
    picks a tier it can price and account for, because a request it cannot
    price is a request it will not make.
  - Its output contract is honoured. On 2026-11-29 the first real request was
    served and then rejected, because it had been mapped onto a task type
    whose validator demands a verdict and a quote while the recipe produces a
    flag report. Policy 0.4.0 added `contradiction_report` for the contract
    the recipe actually has (FINDINGS section 17).

Which action maps to which task type is read from policy, not from a table
here: a task type that serves a recipe's action declares it with
`serves_actions`, and the keys its answers must carry with
`default_required_keys`. One home, so the two cannot drift apart.

Dry run by default. Nothing is called until you ask twice.

Usage:
    python scripts/gateway/handoff.py --file <handoff.json>
    python scripts/gateway/handoff.py --dir logs/contradiction-detection-agent/runs/sample-001-clean/llm-handoff
    python scripts/gateway/handoff.py --file <handoff.json> --run
    python scripts/gateway/handoff.py --file <handoff.json> --run --max-tokens 2000
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gateway.adapters.base import ProviderError
from gateway.adapters.groq import GroqAdapter
from gateway.client import GatewayClient
from gateway.gateway import Gateway
from gateway.logbook import Logbook
from gateway.policy import Policy, UnknownTaskType
from gateway.prices import PriceTable, UnknownModelPrice
from gateway.router import route
from gateway.tiers import TierConfig

LOG_DIR = Path("logs/gateway/runs")


class HandoffError(ValueError):
    """Raised when a handoff artifact cannot be turned into a request."""


def action_map(policy: Policy) -> dict[str, str]:
    """Which recipe action each task type says it serves.

    Declared in policy.json rather than here, so adding a task type for a
    recipe's contract is one edit in one file.
    """
    mapping: dict[str, str] = {}
    for task_type in policy.task_types:
        for action in policy.rule_for(task_type).get("serves_actions") or []:
            mapping[action] = task_type
    return mapping


def read_handoff(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or "llm_needed" not in data:
        raise HandoffError(f"{path.name} is not an llm-handoff artifact")
    return data


def prepare(handoff: dict[str, Any], policy: Policy) -> dict[str, Any]:
    """Turn a recipe's artifact into something the gateway can route.

    The recipe's own prompt survives intact; everything else is advisory.
    """
    action = handoff.get("action")
    task_type = action_map(policy).get(action)
    if task_type is None:
        raise HandoffError(
            f"no task type serves action {action!r}. Add it to a task type's "
            f"serves_actions in policy.json and bump the version -- guessing "
            f"would route real work by coincidence, and a wrong guess is what "
            f"rejected a good answer on 2026-11-29.")

    payload = handoff.get("payload") or {}
    messages = payload.get("messages") or []
    prompt = "\n".join(m.get("content", "") for m in messages
                       if isinstance(m, dict) and m.get("content"))
    if not prompt.strip():
        raise HandoffError("this artifact has an empty payload: nothing to send")

    rule = policy.rule_for(task_type)
    return {
        "task_type": task_type,
        "action": action,
        "prompt": prompt,
        "required_keys": rule.get("default_required_keys"),
        "asked_max_tokens": payload.get("max_tokens"),
        "model_named": handoff.get("model_named_by_original"),
        "already_sent": bool(handoff.get("live_call_performed")),
    }


def plan(request: dict[str, Any], *, policy: Policy, tiers: TierConfig,
         prices: PriceTable, max_tokens: int | None = None) -> dict[str, Any]:
    """What would happen, and what it would cost at most. No calls."""
    decision = route(task_type=request["task_type"], text=request["prompt"],
                     policy=policy, tiers=tiers)
    budget = max_tokens or decision.max_tokens
    spec = tiers.spec(decision.tier)

    notes: list[str] = []
    named = request.get("model_named")
    if named:
        try:
            prices.rates("groq", named)
            notes.append(f"the recipe names {named}, which is priced; the "
                         f"gateway will still route by policy")
        except UnknownModelPrice as exc:
            notes.append(f"the recipe names {named}, which cannot be priced "
                         f"({exc}). Serving it as asked is not possible")
    asked = request.get("asked_max_tokens")
    if isinstance(asked, int) and asked > budget:
        notes.append(f"the recipe asks for {asked} output tokens; this run "
                     f"allows {budget}, so a longer answer would be truncated")
    if request.get("required_keys"):
        notes.append(f"the answer must carry {', '.join(request['required_keys'])}")

    return {
        "tier": decision.tier,
        "escalate_to": decision.escalate_to,
        "max_tokens": budget,
        "prompt_chars": len(request["prompt"]),
        "model_served_by": f"{spec['provider']}:{spec['model']}",
        "cost_ceiling_usd": prices.cost_usd(
            spec["provider"], spec["model"], len(request["prompt"]), budget),
        "explanation": decision.explanation,
        "notes": notes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Serve a recipe's prepared request through the gateway.")
    parser.add_argument("--file", help="one llm-handoff artifact")
    parser.add_argument("--dir", help="a directory of them")
    parser.add_argument("--run", action="store_true",
                        help="actually call the model (default: plan only)")
    parser.add_argument("--max-tokens", type=int,
                        help="override the budget, to measure what the work "
                             "really needs")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    paths: list[Path] = []
    if args.file:
        paths.append(Path(args.file))
    if args.dir:
        paths.extend(sorted(Path(args.dir).glob("*.json")))
    if not paths:
        print("Nothing to do: pass --file or --dir.")
        return 1
    if args.limit:
        paths = paths[:args.limit]

    tiers = TierConfig.load()
    policy = Policy.load(tiers)
    prices = PriceTable.load()

    prepared: list[tuple[Path, dict[str, Any], dict[str, Any]]] = []
    for path in paths:
        try:
            request = prepare(read_handoff(path), policy)
            prepared.append((path, request, plan(request, policy=policy,
                                                 tiers=tiers, prices=prices,
                                                 max_tokens=args.max_tokens)))
        except (HandoffError, UnknownTaskType) as exc:
            print(f"{path.name:<16} skipped -- {exc}")

    if not prepared:
        print("No servable requests found.")
        return 1

    ceiling = sum(p["cost_ceiling_usd"] for _, _, p in prepared)
    print(f"\n{len(prepared)} request(s) ready")
    print(f"policy {policy.version} · tiers {tiers.version} · prices {prices.version}")
    for path, request, p in prepared:
        print(f"\n{path.name}  ({p['prompt_chars']:,} chars) -> {request['task_type']}")
        print(f"  would go to {p['tier']} ({p['model_served_by']}), "
              f"{p['max_tokens']} output tokens, at most "
              f"${p['cost_ceiling_usd']:.6f}")
        print(f"  why: {p['explanation']}")
        for note in p["notes"]:
            print(f"  note: {note}")
    print(f"\nat most ${ceiling:.6f} in total")

    if not args.run:
        print("\nPlan only. Add --run to make these calls.")
        return 0

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        print("\nGROQ_API_KEY is not set. Nothing was called.")
        return 1
    if input("\nType 'yes' to make these calls: ").strip().lower() != "yes":
        print("Cancelled. Nothing was called.")
        return 1

    run_id = datetime.now().strftime("%Y-%m-%dT%H%M%S")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOG_DIR / f"{run_id}-handoff.jsonl"
    client = GatewayClient(logbook=Logbook(log_path, prices),
                           adapters={"groq": GroqAdapter(api_key=api_key)},
                           tiers=tiers.as_client_map(),
                           policy_version=policy.version)
    gateway = Gateway(client=client, policy=policy, tiers=tiers,
                      caller="handoff.py")

    print(f"\n{'file':<16}{'tier':>8}{'out':>6}{'check':>8}{'cost':>11}")
    for path, request, p in prepared:
        try:
            # The budget override has to reach the call, not just the plan.
            # It did not until 2026-11-29, so a measurement at 2,000 tokens
            # quietly ran at policy's 512 and truncated twice.
            result = gateway.handle(task_type=request["task_type"],
                                    text=request["prompt"],
                                    prompt=request["prompt"],
                                    required_keys=request.get("required_keys"),
                                    max_tokens=args.max_tokens)
        except ProviderError as exc:
            print(f"{path.name:<16}  ERROR {str(exc)[:60]}")
            continue
        final = result.records[-1] if result.records else {}
        checked = final.get("validator_result") or {}
        print(f"{path.name:<16}{str(result.final_tier):>8}"
              f"{final.get('tokens_out', 0):>6}"
              f"{'ok' if result.passed else 'FAIL':>8}"
              f"{result.total_cost_usd:>11.6f}")
        if result.error:
            print(f"  error: {result.error}")
        elif not result.passed:
            print(f"  check: {checked.get('reason')} {checked.get('missing') or ''}")
        else:
            print(f"  answer: {result.text[:200]}")

    print(f"\nlogbook {log_path}")
    print("\nOutput-token counts above are what the work actually emitted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())