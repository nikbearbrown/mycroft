from __future__ import annotations

from typing import Any

from ecis.analytics.store import fetch_table
from ecis.quality.completeness import report_completeness


def _safe_table(name: str) -> list[dict[str, Any]]:
    try:
        return fetch_table(name, limit=500)
    except Exception:
        return []


def quality_snapshot(ticker: str | None = None) -> list[dict[str, Any]]:
    reports = report_completeness()
    if ticker:
        reports = [r for r in reports if r.get("ticker") == ticker.upper()]
    vectors = _safe_table("feature_vectors")
    stale_by = {}
    for row in vectors:
        tkr = (row.get("ticker") or "").upper()
        stale_by[tkr] = stale_by.get(tkr, 0) + int(row.get("stale") or 0)
    out = []
    for row in reports:
        tkr = row["ticker"]
        gaps = (
            int(row.get("missing_consensus") or 0)
            + int(row.get("missing_prices") or 0)
            + int(row.get("missing_chroma") or 0)
            + int(row.get("missing_outcomes") or 0)
        )
        stale = stale_by.get(tkr, 0)
        out.append({
            "ticker": tkr,
            "missing_consensus": row.get("missing_consensus"),
            "missing_prices": row.get("missing_prices"),
            "missing_chroma": row.get("missing_chroma"),
            "missing_outcomes": row.get("missing_outcomes"),
            "stale_features": stale,
            "gap_score": gaps + int(stale > 0),
            "flag": "gap" if gaps or stale else "ok",
            "method": "data-quality",
        })
    return out
