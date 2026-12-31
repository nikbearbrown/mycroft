from __future__ import annotations

from typing import Any

import numpy as np

from ecis.guidance_models.revision_features import FEATURE_NAMES, build_revision_rows
from ecis.validation.models import MODELS, fit_family, predict_family, predict_logistic


def _labelled(ticker: str | None, rows: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    source = list(rows) if rows is not None else build_revision_rows(ticker)
    return [r for r in source if r.get("target") is not None and r.get("vector")]


def _shap(vector: list[float], base: list[float], w: np.ndarray) -> list[dict[str, Any]]:
    x = np.asarray(vector, dtype=float)
    b = np.asarray(base, dtype=float)
    coef = w[:-1] if len(w) == len(x) + 1 else w[: len(x)]
    contrib = coef * (x - b)
    order = np.argsort(-np.abs(contrib))
    return [
        {"feature": FEATURE_NAMES[i] if i < len(FEATURE_NAMES) else f"f{i}", "shap": float(contrib[i])}
        for i in order
    ]


def simulate(
    vector: list[float],
    *,
    ticker: str | None = None,
    rows: list[dict[str, Any]] | None = None,
    models: tuple[str, ...] = MODELS,
) -> dict[str, Any]:
    history = _labelled(ticker, rows)
    if len(history) < 2:
        # still score a logistic on the provided vector vs a dummy prior
        X = np.array([vector, vector], dtype=float)
        y = np.array([0.0, 1.0])
        from ecis.validation.models import fit_logistic

        w = fit_logistic(X, y)
        p = float(predict_logistic(np.array([vector], dtype=float), w)[0])
        return {
            "probability": p,
            "prediction": int(p >= 0.5),
            "uncertainty": abs(p - 0.5),
            "models": [{"model": "trees", "probability": p, "prediction": int(p >= 0.5)}],
            "shap": _shap(vector, vector, w),
            "n_train": 0,
        }
    train = history
    probe = {
        "ticker": ticker or train[-1].get("ticker") or "AAA",
        "quarter": "9999-Q4",
        "vector": [float(x) for x in vector],
        "target": 0,
    }
    scores = []
    for kind in models:
        w = fit_family(kind, train)
        p = float(predict_family(kind, [probe], train, w)[0])
        scores.append({"model": kind, "probability": p, "prediction": int(p >= 0.5)})
    primary = next(s for s in scores if s["model"] == "trees")
    w_trees = fit_family("trees", train)
    base = np.mean(np.array([r["vector"] for r in train], dtype=float), axis=0).tolist()
    return {
        "probability": primary["probability"],
        "prediction": primary["prediction"],
        "uncertainty": float(np.std([s["probability"] for s in scores])),
        "models": scores,
        "shap": _shap(vector, base, w_trees),
        "n_train": len(train),
        "features": {FEATURE_NAMES[i]: float(vector[i]) for i in range(min(len(FEATURE_NAMES), len(vector)))},
    }


def flip_sensitive(
    vector: list[float],
    *,
    ticker: str | None = None,
    rows: list[dict[str, Any]] | None = None,
    delta: float = 0.5,
) -> list[str]:
    base = simulate(vector, ticker=ticker, rows=rows, models=("trees",))
    hat = base["prediction"]
    sensitive = []
    for i, name in enumerate(FEATURE_NAMES):
        if i >= len(vector):
            break
        bumped = list(vector)
        bumped[i] = bumped[i] + delta
        nxt = simulate(bumped, ticker=ticker, rows=rows, models=("trees",))
        if nxt["prediction"] != hat:
            sensitive.append(name)
    return sensitive
