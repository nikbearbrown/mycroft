"""Head-to-head ECIS vs analyst consensus: accuracy, calibration, and timing."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ecis.analytics.features import quarter_key
from ecis.guidance_models.revision_features import build_revision_rows
from ecis.prediction.consensus import consensus_delta, consensus_direction
from ecis.prediction.log import list_predictions
from ecis.scoring.metrics import brier_score, expected_calibration_error, skill_score


def _conf_from_delta(delta: float) -> float:
    return float(min(0.95, max(0.5, 0.5 + abs(delta))))


def _from_predictions(ticker: str | None) -> list[dict[str, Any]]:
    out = []
    for row in list_predictions(ticker):
        actual = row.get("actual_direction")
        pred = row.get("predicted_direction")
        if not actual or not pred:
            continue
        tkr = (row.get("ticker") or "").upper()
        out.append({
            "ticker": tkr,
            "quarter": quarter_key(row.get("as_of_date")),
            "ecis_direction": pred,
            "actual_direction": actual,
            "ecis_confidence": float(row.get("predicted_confidence") or 0.5),
            "consensus_direction": consensus_direction(consensus_delta(tkr)),
            "consensus_confidence": _conf_from_delta(consensus_delta(tkr)),
        })
    return out


def _from_revision(ticker: str | None) -> list[dict[str, Any]]:
    out = []
    for row in build_revision_rows(ticker):
        actual = row.get("next_direction")
        if not actual:
            continue
        tkr = (row.get("ticker") or "").upper()
        delta = consensus_delta(tkr)
        out.append({
            "ticker": tkr,
            "quarter": row.get("quarter"),
            "ecis_direction": row.get("current_direction") or "maintained",
            "actual_direction": actual,
            "ecis_confidence": 0.5 + 0.4 * abs(float((row.get("vector") or [0])[0])),
            "consensus_direction": consensus_direction(delta),
            "consensus_confidence": _conf_from_delta(delta),
        })
    return out


def matched_rows(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Pair ECIS and consensus on the same ticker-quarter. Extra `rows` skip FMP."""
    if rows is not None:
        source = list(rows)
    else:
        source = _from_predictions(ticker) or _from_revision(ticker)
    out = []
    for row in source:
        actual = row.get("actual_direction")
        if not actual or not row.get("quarter"):
            continue
        copy = dict(row)
        copy["ticker"] = (row.get("ticker") or "").upper()
        copy["ecis_direction"] = row.get("ecis_direction") or "maintained"
        copy["consensus_direction"] = row.get("consensus_direction") or "maintained"
        copy["ecis_confidence"] = float(row.get("ecis_confidence") or 0.5)
        copy["consensus_confidence"] = float(row.get("consensus_confidence") or 0.5)
        copy["ecis_correct"] = int(copy["ecis_direction"] == actual)
        copy["consensus_correct"] = int(copy["consensus_direction"] == actual)
        out.append(copy)
    return out


def _lead_flags(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_tkr: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_tkr[row["ticker"]].append(row)
    out = []
    for items in by_tkr.values():
        items = sorted(items, key=lambda r: r.get("quarter") or "")
        prior_actual = None
        for row in items:
            copy = dict(row)
            copy["ecis_lead"] = 0
            if (
                prior_actual
                and row["ecis_correct"]
                and not row["consensus_correct"]
                and row["consensus_direction"] == prior_actual
            ):
                copy["ecis_lead"] = 1
            prior_actual = row["actual_direction"]
            out.append(copy)
    return out


def _block(name: str, correct: list[int], conf: list[float], n_lead: int = 0) -> dict[str, Any]:
    acc = sum(correct) / len(correct) if correct else None
    bs = brier_score(conf, correct) if correct else None
    base = sum(correct) / len(correct) if correct else 0.0
    ref = base * (1 - base)
    ece, _ = expected_calibration_error(conf, correct) if correct else (0.0, [])
    return {
        "source": name,
        "accuracy": acc,
        "brier": bs,
        "skill": None if bs is None else skill_score(bs, ref if ref else 1.0),
        "ece": ece,
        "n": len(correct),
        "n_lead": n_lead,
        "method": "consensus-bench",
    }


def benchmark_consensus(
    ticker: str | None = None,
    rows: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = _lead_flags(matched_rows(ticker, rows))
    if not rows:
        return [], []
    leaderboard = [
        _block("ecis", [r["ecis_correct"] for r in rows], [r["ecis_confidence"] for r in rows],
               sum(r["ecis_lead"] for r in rows)),
        _block("consensus", [r["consensus_correct"] for r in rows], [r["consensus_confidence"] for r in rows]),
    ]
    ecis, cons = leaderboard[0], leaderboard[1]
    winner = "tie"
    if (ecis["accuracy"] or 0) > (cons["accuracy"] or 0):
        winner = "ecis"
    elif (cons["accuracy"] or 0) > (ecis["accuracy"] or 0):
        winner = "consensus"
    for row in leaderboard:
        row["winner"] = winner
        row["delta_accuracy"] = (ecis["accuracy"] or 0) - (cons["accuracy"] or 0)
    timing = [{
        "ticker": r["ticker"],
        "quarter": r["quarter"],
        "ecis_direction": r["ecis_direction"],
        "consensus_direction": r["consensus_direction"],
        "actual_direction": r["actual_direction"],
        "ecis_correct": r["ecis_correct"],
        "consensus_correct": r["consensus_correct"],
        "ecis_lead": r["ecis_lead"],
        "ecis_confidence": r["ecis_confidence"],
        "consensus_confidence": r["consensus_confidence"],
        "method": "consensus-timing",
    } for r in rows]
    return leaderboard, timing
