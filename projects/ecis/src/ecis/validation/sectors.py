"""Per-sector Scorecard: Brier, skill, ECE, information ratio, overestimate flags."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ecis.db.ticker_registry import get_ticker
from ecis.scoring.metrics import brier_score, expected_calibration_error, skill_score
from ecis.scoring.significance import information_ratio
from ecis.validation.models import fit_family, predict_family
from ecis.validation.walkforward import folds, labelled_rows, scale_with_train


def _sector(ticker: str) -> str:
    try:
        rec = get_ticker(ticker)
        return (rec or {}).get("sector") or "AI"
    except Exception:
        return "AI"


def enrich_sector(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        copy = dict(row)
        if not copy.get("sector"):
            copy["sector"] = _sector((row.get("ticker") or "").upper())
        out.append(copy)
    return out


def sector_breakdown(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows = enrich_sector(labelled_rows(ticker, rows))
    by_sector: dict[str, list[float]] = defaultdict(list)
    by_y: dict[str, list[int]] = defaultdict(list)
    for _, train, test in folds(rows):
        if len(train) < 2:
            continue
        train_s, test_s = scale_with_train(train, test)
        w = fit_family("trees", train_s)
        p = predict_family("trees", test_s, train_s, w)
        for row, prob in zip(test_s, p):
            sec = row.get("sector") or "AI"
            by_sector[sec].append(float(prob))
            by_y[sec].append(int(row["target"]))
    out = []
    for sector in sorted(by_sector):
        probs = by_sector[sector]
        ys = by_y[sector]
        if not ys:
            continue
        bs = brier_score(probs, ys)
        base = sum(ys) / len(ys)
        ref = base * (1 - base)
        ece, _ = expected_calibration_error(probs, ys)
        excess = [p - y for p, y in zip(probs, ys)]
        ir = information_ratio(excess) if len(excess) >= 2 else 0.0
        bias = (sum(probs) / len(probs)) - base
        out.append({
            "sector": sector,
            "brier": bs,
            "skill": skill_score(bs, ref if ref else 1.0),
            "ece": ece,
            "information_ratio": ir,
            "accuracy": sum(int(p >= 0.5) == y for p, y in zip(probs, ys)) / len(ys),
            "n": len(ys),
            "bias": bias,
            "flag": "overestimate" if bias > 0.15 else "ok",
            "method": "sector-audit",
        })
    return out
