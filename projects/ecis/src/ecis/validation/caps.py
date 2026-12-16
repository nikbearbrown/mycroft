"""Market-cap equity audit: large / mid / small prediction quality."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ecis.db.ticker_registry import get_ticker
from ecis.scoring.metrics import brier_score, expected_calibration_error, skill_score
from ecis.validation.models import fit_family, predict_family
from ecis.validation.walkforward import folds, labelled_rows, scale_with_train

LARGE = 10_000_000_000
MID = 2_000_000_000


def cap_tier(market_cap: float | None) -> str:
    if market_cap is None:
        return "unknown"
    if market_cap >= LARGE:
        return "large"
    if market_cap >= MID:
        return "mid"
    return "small"


def _cap(ticker: str) -> float | None:
    try:
        rec = get_ticker(ticker)
        val = (rec or {}).get("market_cap")
        return None if val is None else float(val)
    except Exception:
        return None


def enrich_cap(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        copy = dict(row)
        cap = copy.get("market_cap")
        if cap is None:
            cap = _cap((row.get("ticker") or "").upper())
            copy["market_cap"] = cap
        if not copy.get("cap_tier"):
            copy["cap_tier"] = cap_tier(None if cap is None else float(cap))
        out.append(copy)
    return out


def cap_audit(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows = enrich_cap(labelled_rows(ticker, rows))
    by_p: dict[str, list[float]] = defaultdict(list)
    by_y: dict[str, list[int]] = defaultdict(list)
    for _, train, test in folds(rows):
        if len(train) < 2:
            continue
        train_s, test_s = scale_with_train(train, test)
        w = fit_family("trees", train_s)
        p = predict_family("trees", test_s, train_s, w)
        for row, prob in zip(test_s, p):
            tier = row.get("cap_tier") or "unknown"
            by_p[tier].append(float(prob))
            by_y[tier].append(int(row["target"]))
    out = []
    for tier in ("large", "mid", "small", "unknown"):
        probs = by_p.get(tier) or []
        ys = by_y.get(tier) or []
        if not ys:
            continue
        bs = brier_score(probs, ys)
        base = sum(ys) / len(ys)
        ref = base * (1 - base)
        ece, _ = expected_calibration_error(probs, ys)
        out.append({
            "tier": tier,
            "brier": bs,
            "skill": skill_score(bs, ref if ref else 1.0),
            "ece": ece,
            "accuracy": sum(int(p >= 0.5) == y for p, y in zip(probs, ys)) / len(ys),
            "mean_confidence": sum(probs) / len(probs),
            "n": len(ys),
            "method": "cap-audit",
        })
    return out
