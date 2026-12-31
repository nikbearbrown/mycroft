from __future__ import annotations

from typing import Any

from ecis.analytics.store import replace_rows
from ecis.studio.confusion import confusion_matrices
from ecis.studio.experiments import log_experiment
from ecis.studio.project import project_embeddings
from ecis.studio.quality_board import quality_snapshot


def refresh_studio(ticker: str | None = None) -> dict[str, Any]:
    points = project_embeddings(ticker)
    matrices = confusion_matrices(ticker)
    quality = quality_snapshot(ticker)
    experiment = log_experiment("studio-refresh", model_version="rev-v1", notes="auto snapshot")
    counts = {
        "embedding_projections": replace_rows(
            "embedding_projections",
            points,
            ("ticker", "quarter", "sector", "regime", "revision", "method", "x", "y", "hover", "seed"),
        ),
        "confusion_cells": replace_rows(
            "confusion_cells",
            matrices,
            ("model", "quarter", "predicted", "actual", "n", "share", "method"),
        ),
        "experiments": replace_rows(
            "experiments",
            [experiment],
            ("name", "model_version", "hyperparams_json", "metrics_json", "data_snapshot",
             "walkforward_accuracy", "walkforward_brier", "notes", "run_at", "method"),
        ),
        "data_quality": replace_rows(
            "data_quality",
            quality,
            ("ticker", "missing_consensus", "missing_prices", "missing_chroma",
             "missing_outcomes", "stale_features", "gap_score", "flag", "method"),
        ),
    }
    return {"ticker": ticker, "tables": counts}
