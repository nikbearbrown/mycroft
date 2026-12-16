"""Component impact study: drop one pipeline piece, re-run walk-forward, rank lift."""

from __future__ import annotations

from typing import Any

import numpy as np

from ecis.scoring.metrics import brier_score
from ecis.validation.models import fit_logistic, predict_logistic
from ecis.validation.walkforward import folds, labelled_rows, scale_with_train

COMPONENTS: dict[str, dict[str, Any]] = {
    "calibration": {"drop_idx": (1,)},
    "contradiction": {"drop_idx": (4,)},
    "shap": {"drop_idx": (2,)},
    "uncertainty": {"drop_high_hedge": 0.7},
    "spillover": {"drop_idx": (8,)},
    "analyst": {"drop_idx": (4,)},
    "attention": {"uniform": True},
    "topic": {"drop_idx": (6,)},
    "coreference": {"drop_idx": ()},
    "decay": {"drop_idx": (7,)},
    "false_positive": {"drop_high_hedge": 0.6},
    "chaining": {"no_lag": True},
}


def _matrix(rows: list[dict[str, Any]], spec: dict[str, Any], history: list[dict[str, Any]]) -> np.ndarray:
    X = np.array([r["vector"] for r in rows], dtype=float)
    for idx in spec.get("drop_idx") or ():
        if 0 <= idx < X.shape[1]:
            X[:, idx] = 0.0
    if spec.get("uniform"):
        X = np.ones_like(X) * np.mean(X, axis=1, keepdims=True)
    if not spec.get("no_lag") and history:
        lag = []
        for row in rows:
            tkr = (row.get("ticker") or "").upper()
            q = row.get("quarter") or ""
            earlier = [
                r for r in history
                if (r.get("ticker") or "").upper() == tkr and (r.get("quarter") or "") < q
            ]
            if earlier:
                prev = max(earlier, key=lambda r: r.get("quarter") or "")
                lag.append(prev["vector"])
            else:
                lag.append(row["vector"])
        X = 0.5 * X + 0.5 * np.array(lag, dtype=float)
    return X


def _filter(rows: list[dict[str, Any]], spec: dict[str, Any]) -> list[dict[str, Any]]:
    thresh = spec.get("drop_high_hedge")
    if thresh is None:
        return rows
    kept = []
    for row in rows:
        hedge = float((row.get("vector") or [0])[0])
        if hedge < thresh:
            kept.append(row)
    return kept or rows


def _brier_path(rows: list[dict[str, Any]], spec: dict[str, Any] | None) -> float | None:
    spec = spec or {}
    probs: list[float] = []
    ys: list[int] = []
    for _, train, test in folds(rows):
        train_s, test_s = scale_with_train(train, test)
        train_f = _filter(train_s, spec)
        if len(train_f) < 2:
            continue
        Xtr = _matrix(train_f, spec, train_f)
        ytr = np.array([int(r["target"]) for r in train_f], dtype=float)
        w = fit_logistic(Xtr, ytr)
        Xte = _matrix(test_s, spec, train_f)
        p = predict_logistic(Xte, w)
        probs.extend(p.tolist())
        ys.extend(int(r["target"]) for r in test_s)
    if not ys:
        return None
    return brier_score(probs, ys)


def component_impact(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows = labelled_rows(ticker, rows)
    full = _brier_path(rows, {})
    out = []
    for name, spec in COMPONENTS.items():
        ablated = _brier_path(rows, spec)
        delta = None if full is None or ablated is None else ablated - full
        out.append({
            "component": name,
            "brier_full": full,
            "brier_ablated": ablated,
            "delta": delta,
            "n": len(rows),
            "method": "component-impact",
        })
    ranked = sorted(out, key=lambda r: -(r["delta"] if r["delta"] is not None else -1e9))
    for i, row in enumerate(ranked, start=1):
        row["rank"] = i
    return ranked
