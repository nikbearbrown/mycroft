"""Serve a recipe's own prepared request through the gateway.

Sprint 13 built this to give `contradiction-detection-agent` a path it can
take when its approval gate clears. Sprint 14 uses it as a measuring
instrument too: `--tier` forces a tier so the same real requests can be run
on cheap and on mid and compared, which is the real-traffic version of the
Sprint 7 baseline.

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

Two modes, and they are not the same thing:

  serving     (default) routes by policy, checks, retries once. What a caller
              would actually get.
  measuring   (--tier) forces one tier and makes exactly one attempt, with no
              retry. A retry would mix two tiers into one number and make the
              comparison meaningless.

Dry run by default. Nothing is called until you ask twice.

Usage:
    python scripts/gateway/handoff.py --dir <llm-handoff dir>
    python scripts/gateway/handoff.py --dir <dir> --run
    python scripts/gateway/handoff.py --dir <dir> --run --tier cheap --out cheap.json
    python scripts/gateway/handoff.py --dir <dir> --run --tier mid --out mid.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gateway import validators
from gateway.adapters.base import LLMResponse, ProviderError
from gateway.adapters.groq import GroqAdapter
from gateway.client import GatewayClient
from gateway.gateway import Gateway
from gateway.logbook import Logbook
from gateway.policy import Policy, UnknownTaskType
from gateway.prices import PriceTable, UnknownModelPrice
from gateway.router import budget_for, route
from gateway.tiers import TierConfig

LOG_DIR = Path("logs/gateway/runs")
RESULTS_DIR = Path(__file__).with_name("bench") / "results"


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
         prices: PriceTable, max_tokens: int | None = None,
         tier: str | None = None) -> dict[str, Any]:
    """What would happen, and what it would cost at most. No calls."""
    decision = route(task_type=request["task_type"], text=request["prompt"],
                     policy=policy, tiers=tiers)
    rule = policy.rule_for(request["task_type"])
    chosen = tier or decision.tier
    budget = max_tokens or (budget_for(rule, chosen, policy) if tier
                            else decision.max_tokens)
    spec = tiers.spec(chosen)

    notes: list[str] = []
    if tier:
        notes.append(f"measuring: forced onto {tier}, one attempt, no retry")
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
        "tier": chosen,
        "escalate_to": None if tier else decision.escalate_to,
        "max_tokens": budget,
        "prompt_chars": len(request["prompt"]),
        "model_served_by": f"{spec['provider']}:{spec['model']}",
        "cost_ceiling_usd": prices.cost_usd(
            spec["provider"], spec["model"], len(request["prompt"]), budget),
        "explanation": decision.explanation,
        "notes": notes,
    }


def measure_one(client: GatewayClient, request: dict[str, Any], *,
                policy: Policy, tier: str, max_tokens: int | None) -> dict[str, Any]:
    """One forced-tier attempt, checked but never retried."""
    rule = policy.rule_for(request["task_type"])
    budget = max_tokens or budget_for(rule, tier, policy)

    def check(response: LLMResponse) -> dict[str, Any]:
        return validators.check(
            rule["validator"], response.text,
            tokens_out=response.tokens_out, max_tokens=budget,
            labels=rule.get("labels"), required_keys=request.get("required_keys"),
            input_text=request["prompt"])

    call = client.call(task_type=request["task_type"], caller="handoff.py",
                       tier=tier, prompt=request["prompt"], max_tokens=budget,
                       routing_reason="override", check=check,
                       notes=f"measuring {request['action']} on {tier}")
    checked = call.validator_result or {}
    # The budget is recorded, not inferred. Until Sprint 16 a result file only
    # revealed the budget when some call had hit it, so the one run you could
    # read the ceiling off was the one whose lengths the ceiling had censored.
    return {"tier": tier, "passed": call.passed, "budget": budget,
            "reason": checked.get("reason", ""),
            "tokens_out": int(call.record["tokens_out"]),
            "cost_usd": float(call.record["cost_usd"]),
            "latency_ms": int(call.record["latency_ms"]),
            "text": call.response.text}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Serve a recipe's prepared request through the gateway.")
    parser.add_argument("--file", help="one llm-handoff artifact")
    parser.add_argument("--dir", help="a directory of them")
    parser.add_argument("--run", action="store_true",
                        help="actually call the model (default: plan only)")
    parser.add_argument("--tier", help="force a tier and make one attempt, "
                                       "for measurement rather than serving")
    parser.add_argument("--max-tokens", type=int,
                        help="override the budget, to measure what the work "
                             "really needs")
    parser.add_argument("--out", help="write a results JSON to bench/results/")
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
    if args.tier and args.tier not in policy.tier_order:
        print(f"Unknown tier {args.tier!r}. Known: {policy.tier_order}")
        return 1

    prepared: list[tuple[Path, dict[str, Any], dict[str, Any]]] = []
    for path in paths:
        try:
            request = prepare(read_handoff(path), policy)
            prepared.append((path, request,
                             plan(request, policy=policy, tiers=tiers,
                                  prices=prices, max_tokens=args.max_tokens,
                                  tier=args.tier)))
        except (HandoffError, UnknownTaskType) as exc:
            print(f"{path.name:<16} skipped -- {exc}")

    if not prepared:
        print("No servable requests found.")
        return 1

    ceiling = sum(p["cost_ceiling_usd"] for _, _, p in prepared)
    print(f"\n{len(prepared)} request(s) ready"
          + (f", measuring on {args.tier}" if args.tier else ""))
    print(f"policy {policy.version} · tiers {tiers.version} · prices {prices.version}")
    for path, request, p in prepared:
        print(f"\n{path.name}  ({p['prompt_chars']:,} chars) -> {request['task_type']}")
        print(f"  would go to {p['tier']} ({p['model_served_by']}), "
              f"{p['max_tokens']} output tokens, at most "
              f"${p['cost_ceiling_usd']:.6f}")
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

    rows: list[dict[str, Any]] = []
    print(f"\n{'file':<16}{'tier':>8}{'out':>6}{'check':>8}{'cost':>11}{'ms':>7}")
    for path, request, p in prepared:
        try:
            if args.tier:
                row = measure_one(client, request, policy=policy,
                                  tier=args.tier, max_tokens=args.max_tokens)
            else:
                # The budget override has to reach the call, not just the plan.
                # It did not until 2026-11-29, so a measurement at 2,000 tokens
                # quietly ran at policy's 512 and truncated twice.
                result = gateway.handle(task_type=request["task_type"],
                                        text=request["prompt"],
                                        prompt=request["prompt"],
                                        required_keys=request.get("required_keys"),
                                        max_tokens=args.max_tokens)
                final = result.records[-1] if result.records else {}
                checked = final.get("validator_result") or {}
                row = {"tier": result.final_tier, "passed": result.passed,
                       "reason": checked.get("reason", ""),
                       "tokens_out": int(final.get("tokens_out", 0)),
                       "cost_usd": result.total_cost_usd,
                       "latency_ms": result.total_latency_ms,
                       "text": result.text, "escalated": result.escalated,
                       "error": result.error}
        except ProviderError as exc:
            print(f"{path.name:<16}  ERROR {str(exc)[:60]}")
            rows.append({"file": path.name, "error": str(exc)})
            continue

        row["file"] = path.name
        rows.append(row)
        print(f"{path.name:<16}{str(row['tier']):>8}{row['tokens_out']:>6}"
              f"{'ok' if row['passed'] else 'FAIL':>8}"
              f"{row['cost_usd']:>11.6f}{row['latency_ms']:>7}")
        if not row["passed"] and row.get("reason"):
            print(f"  check: {row['reason']}")

    served = [r for r in rows if not r.get("error")]
    if served:
        passed = [r for r in served if r["passed"]]
        print(f"\n{len(passed)}/{len(served)} passed · "
              f"${sum(r['cost_usd'] for r in served):.6f} total · "
              f"{sum(r['tokens_out'] for r in served) / len(served):.0f} "
              f"mean output tokens")

    print(f"\nlogbook {log_path}")

    if args.out:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        out = RESULTS_DIR / args.out
        out.write_text(json.dumps({
            "run_id": run_id, "run_on": date.today().isoformat(),
            "mode": "measure" if args.tier else "serve",
            "forced_tier": args.tier,
            "policy_version": policy.version, "prices_version": prices.version,
            "max_tokens_override": args.max_tokens,
            "budgets": sorted({r["budget"] for r in rows if r.get("budget")}),
            "rows": rows,
        }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"results {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())