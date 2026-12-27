"""Persist consensus bench, A/B, freshness, and feature-store snapshots."""

from __future__ import annotations

from typing import Any

from ecis.analytics.store import append_rows, replace_rows
from ecis.attention.notify import deliver
from ecis.governance.abtest import default_universe, run_ab, stratify
from ecis.governance.consensus import benchmark_consensus
from ecis.governance.feature_store import persist_vectors, snapshot
from ecis.governance.freshness import score_freshness
from ecis.guidance_models.revision_features import build_revision_rows


def _ab_from_revision(ticker: str | None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = []
    for row in build_revision_rows(ticker):
        if row.get("target") is None:
            continue
        y = int(row["target"])
        hedge = float((row.get("vector") or [0])[0])
        rows.append({
            "ticker": row["ticker"],
            "quarter": row["quarter"],
            "y": y,
            "control_hat": 0,
            "treatment_hat": int(hedge >= 0.4),
        })
    if not rows:
        assigned = stratify(default_universe(ticker))
        return assigned, [{
            "effect": None, "p_value": 1.0, "n_treatment": 0, "n_control": 0,
            "accuracy_treatment": None, "accuracy_control": None,
            "significant": 0, "rollout": "hold", "candidate": "treatment",
            "control": "control", "method": "ab-test", "n_perm": 0,
        }]
    return run_ab(rows)


def refresh_governance(ticker: str | None = None) -> dict[str, Any]:
    board, timing = benchmark_consensus(ticker)
    assigned, ab = _ab_from_revision(ticker)
    fresh, recs = score_freshness()
    vectors = snapshot(ticker)
    notes = deliver([
        {
            "alert_type": "retrain",
            "ticker": ticker,
            "severity": r.get("severity") or "warning",
            "message": r.get("message"),
            "suppressed": 0,
        }
        for r in recs
    ]) if recs else []
    counts = {
        "consensus_leaderboard": replace_rows(
            "consensus_leaderboard",
            board,
            ("source", "accuracy", "brier", "skill", "ece", "n", "n_lead", "winner", "delta_accuracy", "method"),
        ),
        "consensus_timing": replace_rows(
            "consensus_timing",
            timing,
            ("ticker", "quarter", "ecis_direction", "consensus_direction", "actual_direction",
             "ecis_correct", "consensus_correct", "ecis_lead", "ecis_confidence",
             "consensus_confidence", "method"),
        ),
        "ab_assignments": replace_rows(
            "ab_assignments",
            assigned,
            ("ticker", "sector", "arm", "quarter", "method"),
        ),
        "ab_results": replace_rows(
            "ab_results",
            ab,
            ("candidate", "control", "effect", "p_value", "n_treatment", "n_control",
             "accuracy_treatment", "accuracy_control", "significant", "rollout", "n_perm", "method"),
        ),
        "model_freshness": replace_rows(
            "model_freshness",
            fresh,
            ("model", "freshness", "psi", "decay", "embed_drift", "age_quarters",
             "threshold", "recommend_retrain", "reasons", "method"),
        ),
        "retrain_recommendations": replace_rows(
            "retrain_recommendations",
            recs,
            ("model", "freshness", "threshold", "reasons", "severity", "message", "method"),
        ),
        "feature_vectors": persist_vectors(vectors),
        "feature_rollbacks": replace_rows(
            "feature_rollbacks",
            [],
            ("from_version", "to_version", "n", "reason", "method"),
        ),
    }
    if notes:
        counts["alert_notifications"] = append_rows(
            "alert_notifications",
            notes,
            ("alert_type", "ticker", "severity", "message", "deep_link", "channel", "status", "frequency", "method"),
        )
    return {"ticker": ticker, "tables": counts}
