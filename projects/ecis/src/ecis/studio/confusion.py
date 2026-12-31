"""Per-model per-quarter confusion matrices for direction and revision predictions."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ecis.analytics.features import quarter_key
from ecis.prediction.log import list_predictions
from ecis.guidance_models.revision_features import build_revision_rows
from ecis.validation.models import MODELS, fit_family, predict_family
from ecis.validation.walkforward import folds, labelled_rows, scale_with_train

LABELS = ("raised", "lowered", "maintained", "none")


def _cell(pred: str, actual: str) -> tuple[str, str]:
    p = (pred or "none").lower()
    a = (actual or "none").lower()
    if p not in LABELS:
        p = "none"
    if a not in LABELS:
        a = "none"
    return p, a


def from_prediction_log(ticker: str | None = None) -> list[dict[str, Any]]:
    counts: dict[tuple[str, str, str, str], int] = defaultdict(int)
    for row in list_predictions(ticker):
        actual = row.get("actual_direction")
        if not actual:
            continue
        pred, act = _cell(row.get("predicted_direction"), actual)
        q = quarter_key(row.get("as_of_date"))
        model = row.get("model_name") or "forecast"
        counts[(model, q, pred, act)] += 1
    return _rows(counts)


def from_walkforward(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    labelled = labelled_rows(ticker, rows)
    counts: dict[tuple[str, str, str, str], int] = defaultdict(int)
    for q, train, test in folds(labelled):
        train_s, test_s = scale_with_train(train, test)
        for kind in MODELS:
            w = fit_family(kind, train_s)
            p = predict_family(kind, test_s, train_s, w)
            for row, prob in zip(test_s, p):
                hat = "raised" if float(prob) >= 0.5 else "maintained"
                # binary revision: 1 → direction change encoded as lowered vs maintained
                actual_bit = int(row["target"])
                pred_bit = int(float(prob) >= 0.5)
                pred = "revised" if pred_bit else "held"
                actual = "revised" if actual_bit else "held"
                counts[(kind, q, pred, actual)] += 1
    return _rows(counts, labels=("revised", "held"))


def from_revision_nowcast(ticker: str | None = None) -> list[dict[str, Any]]:
    counts: dict[tuple[str, str, str, str], int] = defaultdict(int)
    for row in build_revision_rows(ticker):
        actual = row.get("next_direction")
        if not actual:
            continue
        pred, act = _cell(row.get("current_direction"), actual)
        counts[("language-nowcast", row.get("quarter") or "", pred, act)] += 1
    return _rows(counts)


def _rows(
    counts: dict[tuple[str, str, str, str], int],
    labels: tuple[str, ...] = LABELS,
) -> list[dict[str, Any]]:
    out = []
    models = sorted({k[0] for k in counts})
    quarters = sorted({k[1] for k in counts})
    for model in models:
        for q in quarters:
            total = sum(c for (m, qq, _, _), c in counts.items() if m == model and qq == q)
            for pred in labels:
                for actual in labels:
                    n = counts.get((model, q, pred, actual), 0)
                    if n == 0 and total == 0:
                        continue
                    out.append({
                        "model": model,
                        "quarter": q,
                        "predicted": pred,
                        "actual": actual,
                        "n": n,
                        "share": (n / total) if total else 0.0,
                        "method": "confusion",
                    })
    return out


def confusion_matrices(
    ticker: str | None = None,
    rows: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if rows is not None:
        return from_walkforward(ticker, rows)
    logged = from_prediction_log(ticker)
    if logged:
        return logged
    wf = from_walkforward(ticker)
    if wf:
        return wf
    return from_revision_nowcast(ticker)
