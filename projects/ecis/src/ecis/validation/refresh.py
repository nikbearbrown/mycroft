"""Persist walk-forward, component impact, sector, and market-cap snapshots."""

from __future__ import annotations

from typing import Any

from ecis.analytics.store import replace_rows
from ecis.validation.caps import cap_audit
from ecis.validation.impact import component_impact
from ecis.validation.sectors import sector_breakdown
from ecis.validation.walkforward import walk_forward


def refresh_validation(ticker: str | None = None) -> dict[str, Any]:
    scores, curves = walk_forward(ticker)
    impact = component_impact(ticker)
    sectors = sector_breakdown(ticker)
    caps = cap_audit(ticker)
    counts = {
        "walkforward_scores": replace_rows(
            "walkforward_scores",
            scores,
            ("model", "quarter", "n_train", "n_test", "max_train_quarter",
             "accuracy", "brier", "skill", "n", "method"),
        ),
        "walkforward_curves": replace_rows(
            "walkforward_curves",
            curves,
            ("model", "quarter", "rolling_accuracy", "rolling_brier", "accuracy", "brier", "n", "method"),
        ),
        "component_impact": replace_rows(
            "component_impact",
            impact,
            ("component", "brier_full", "brier_ablated", "delta", "rank", "n", "method"),
        ),
        "sector_accuracy": replace_rows(
            "sector_accuracy",
            sectors,
            ("sector", "brier", "skill", "ece", "information_ratio", "accuracy", "n", "bias", "flag", "method"),
        ),
        "cap_equity": replace_rows(
            "cap_equity",
            caps,
            ("tier", "brier", "skill", "ece", "accuracy", "mean_confidence", "n", "method"),
        ),
    }
    return {"ticker": ticker, "tables": counts}
