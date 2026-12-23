"""Stratified A/B assignment for model variants."""

from __future__ import annotations

import random
from collections import defaultdict
from typing import Any

from ecis.db.ticker_registry import get_ticker, list_tickers
from ecis.scoring.significance import permutation_pvalue


def _sector(ticker: str) -> str:
    try:
        rec = get_ticker(ticker)
        return (rec or {}).get("sector") or "AI"
    except Exception:
        return "AI"


def stratify(
    tickers: list[str],
    *,
    sectors: dict[str, str] | None = None,
    treatment_frac: float = 0.5,
    seed: int = 7,
    quarter: str | None = None,
) -> list[dict[str, Any]]:
    """Random assignment balanced by sector. Returns one row per ticker."""
    rng = random.Random(seed)
    buckets: dict[str, list[str]] = defaultdict(list)
    for tkr in sorted({(t or "").upper() for t in tickers if t}):
        sec = (sectors or {}).get(tkr) or _sector(tkr)
        buckets[sec].append(tkr)
    out = []
    for sec, names in sorted(buckets.items()):
        rng.shuffle(names)
        n_t = max(1, round(len(names) * treatment_frac)) if len(names) > 1 else 0
        if len(names) == 1:
            n_t = 1 if rng.random() < treatment_frac else 0
        for i, tkr in enumerate(names):
            out.append({
                "ticker": tkr,
                "sector": sec,
                "arm": "treatment" if i < n_t else "control",
                "quarter": quarter,
                "method": "ab-assign",
            })
    return out


def _hits(rows: list[dict[str, Any]], assignments: list[dict[str, Any]]) -> tuple[list[float], list[float]]:
    arm = {a["ticker"]: a["arm"] for a in assignments}
    treat, ctrl = [], []
    for row in rows:
        tkr = (row.get("ticker") or "").upper()
        which = arm.get(tkr)
        if which == "treatment":
            treat.append(float(row.get("treatment_hit", int(row.get("treatment_hat") == row.get("y")))))
        elif which == "control":
            ctrl.append(float(row.get("control_hit", int(row.get("control_hat") == row.get("y")))))
    return treat, ctrl


def treatment_effect(
    treat: list[float],
    ctrl: list[float],
    n_perm: int = 500,
    seed: int = 7,
) -> dict[str, Any]:
    if not treat or not ctrl:
        return {
            "effect": None, "p_value": 1.0, "n_treatment": len(treat),
            "n_control": len(ctrl), "significant": 0, "n_perm": n_perm,
        }
    obs = (sum(treat) / len(treat)) - (sum(ctrl) / len(ctrl))
    pooled = treat + ctrl
    n_t = len(treat)
    rng = random.Random(seed)
    null = []
    for _ in range(n_perm):
        rng.shuffle(pooled)
        null.append((sum(pooled[:n_t]) / n_t) - (sum(pooled[n_t:]) / max(len(pooled) - n_t, 1)))
    p = permutation_pvalue(obs, null, "greater")
    return {
        "effect": obs,
        "p_value": p,
        "n_treatment": len(treat),
        "n_control": len(ctrl),
        "accuracy_treatment": sum(treat) / len(treat),
        "accuracy_control": sum(ctrl) / len(ctrl),
        "significant": int(p < 0.05 and obs > 0),
        "n_perm": n_perm,
        "method": "ab-test",
    }


def run_ab(
    rows: list[dict[str, Any]],
    *,
    seed: int = 7,
    n_perm: int = 500,
    treatment_frac: float = 0.5,
    quarter: str | None = None,
    assignments: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    tickers = sorted({(r.get("ticker") or "").upper() for r in rows})
    sectors = {}
    for r in rows:
        tkr = (r.get("ticker") or "").upper()
        if r.get("sector"):
            sectors[tkr] = r["sector"]
    assigned = assignments or stratify(tickers, sectors=sectors, treatment_frac=treatment_frac, seed=seed, quarter=quarter)
    treat, ctrl = _hits(rows, assigned)
    result = treatment_effect(treat, ctrl, n_perm=n_perm, seed=seed)
    result["candidate"] = "treatment"
    result["control"] = "control"
    result["rollout"] = "promote" if result["significant"] else "hold"
    return assigned, [result]


def default_universe(ticker: str | None = None) -> list[str]:
    if ticker:
        return [ticker.upper()]
    try:
        return [r["ticker"] for r in list_tickers()]
    except Exception:
        return []
