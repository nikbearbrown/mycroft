"""Confidence-weighted simulated position sizes."""

from __future__ import annotations

from typing import Any

from ecis.analytics.store import fetch_table
from ecis.db.ticker_registry import get_ticker
from ecis.portfolio.encoder import score_multitask

MAX_NAME = 0.15
MAX_SECTOR = 0.40


def _sector(ticker: str) -> str:
    try:
        rec = get_ticker(ticker)
        return (rec or {}).get("sector") or "AI"
    except Exception:
        return "AI"


def _uncertainty() -> dict[tuple[str, str], float]:
    out: dict[tuple[str, str], float] = {}
    try:
        for row in fetch_table("uncertainty_ensemble", limit=500):
            n_high = float(row.get("n_high") or 0)
            out[((row.get("ticker") or "").upper(), row.get("quarter") or "")] = min(1.0, n_high / 5.0)
    except Exception:
        pass
    return out


def size_positions(
    predictions: list[dict[str, Any]] | None = None,
    ticker: str | None = None,
) -> list[dict[str, Any]]:
    preds = list(predictions) if predictions is not None else score_multitask(ticker)
    unc = _uncertainty()
    active = [p for p in preds if p.get("direction_prob") is not None]
    n = max(len(active), 1)
    equal = 1.0 / n
    raw = []
    for row in active:
        tkr = (row.get("ticker") or "").upper()
        q = row.get("quarter") or ""
        conf = float(row.get("direction_prob") or 0)
        u = unc.get((tkr, q), 0.0)
        if int(row.get("direction_hat") or 0) == 0:
            signed = -(conf * (1.0 - u))
        else:
            signed = conf * (1.0 - u)
        size = max(-MAX_NAME, min(MAX_NAME, signed * MAX_NAME / 0.5))
        raw.append({
            "ticker": tkr,
            "quarter": q,
            "sector": _sector(tkr),
            "confidence": conf,
            "uncertainty": u,
            "equal_weight": equal,
            "raw_size": size,
            "direction_hat": row.get("direction_hat"),
            "direction_actual": row.get("direction_actual"),
            "method": "confidence-weighted",
        })
    by_q: dict[str, list[dict[str, Any]]] = {}
    for row in raw:
        by_q.setdefault(row["quarter"] or "", []).append(row)
    out = []
    for q, items in by_q.items():
        sector_sum: dict[str, float] = {}
        for row in items:
            sector_sum[row["sector"]] = sector_sum.get(row["sector"], 0.0) + abs(row["raw_size"])
        for row in items:
            scale = 1.0
            tot = sector_sum.get(row["sector"], 0.0)
            if tot > MAX_SECTOR:
                scale = MAX_SECTOR / tot
            size = row["raw_size"] * scale
            out.append({
                **row,
                "size": size,
                "capped": int(abs(size) < abs(row["raw_size"]) - 1e-9 or abs(size) >= MAX_NAME - 1e-9),
            })
    return out
