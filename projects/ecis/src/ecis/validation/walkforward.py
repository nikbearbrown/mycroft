"""Walk-forward backtest: train on all prior quarters, predict the next. No lookahead."""

from __future__ import annotations

from typing import Any

import numpy as np

from ecis.guidance_models.revision_features import build_revision_rows
from ecis.scoring.metrics import brier_score, skill_score
from ecis.validation.models import MODELS, fit_family, predict_family


def labelled_rows(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    source = list(rows) if rows is not None else build_revision_rows(ticker)
    out = []
    for row in source:
        if row.get("target") is None or not row.get("vector") or not row.get("quarter"):
            continue
        copy = dict(row)
        copy["vector"] = [float(x) for x in row["vector"]]
        out.append(copy)
    return out


def folds(rows: list[dict[str, Any]]) -> list[tuple[str, list[dict[str, Any]], list[dict[str, Any]]]]:
    """Each fold: (test_quarter, train_rows with quarter < test, test_rows)."""
    qs = sorted({r["quarter"] for r in rows})
    out = []
    for q in qs:
        train = [r for r in rows if (r.get("quarter") or "") < q]
        test = [r for r in rows if r.get("quarter") == q]
        if len(train) < 2 or not test:
            continue
        out.append((q, train, test))
    return out


def scale_with_train(
    train: list[dict[str, Any]],
    test: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Z-score using train statistics only so test never leaks into scaling."""
    Xtr = np.array([r["vector"] for r in train], dtype=float)
    mean = Xtr.mean(axis=0)
    std = Xtr.std(axis=0, ddof=1)
    std = np.where(std < 1e-9, 1.0, std)

    def apply(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        scaled = []
        for row in items:
            copy = dict(row)
            copy["vector"] = ((np.asarray(row["vector"], dtype=float) - mean) / std).tolist()
            scaled.append(copy)
        return scaled

    return apply(train), apply(test)


def _metrics(probs: np.ndarray, y: np.ndarray) -> dict[str, float | int | None]:
    hats = (probs >= 0.5).astype(int)
    acc = float(np.mean(hats == y)) if len(y) else None
    bs = brier_score(probs.tolist(), [int(v) for v in y]) if len(y) else None
    base = float(np.mean(y)) if len(y) else 0.0
    ref = base * (1 - base)
    return {
        "accuracy": acc,
        "brier": bs,
        "skill": None if bs is None else skill_score(bs, ref if ref else 1.0),
        "n": int(len(y)),
    }


def walk_forward(
    ticker: str | None = None,
    rows: list[dict[str, Any]] | None = None,
    models: tuple[str, ...] = MODELS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = labelled_rows(ticker, rows)
    scores: list[dict[str, Any]] = []
    for q, train, test in folds(rows):
        train_s, test_s = scale_with_train(train, test)
        y = np.array([int(r["target"]) for r in test_s], dtype=float)
        max_train = max(r["quarter"] for r in train)
        for kind in models:
            w = fit_family(kind, train_s)
            p = predict_family(kind, test_s, train_s, w)
            m = _metrics(p, y)
            scores.append({
                "model": kind,
                "quarter": q,
                "n_train": len(train),
                "n_test": len(test),
                "max_train_quarter": max_train,
                "accuracy": m["accuracy"],
                "brier": m["brier"],
                "skill": m["skill"],
                "n": m["n"],
                "method": "walk-forward",
            })
    curves: list[dict[str, Any]] = []
    by_model: dict[str, list[dict[str, Any]]] = {}
    for row in scores:
        by_model.setdefault(row["model"], []).append(row)
    for kind, items in by_model.items():
        items = sorted(items, key=lambda r: r["quarter"])
        accs, briers = [], []
        for row in items:
            if row["accuracy"] is not None:
                accs.append(row["accuracy"])
            if row["brier"] is not None:
                briers.append(row["brier"])
            curves.append({
                "model": kind,
                "quarter": row["quarter"],
                "rolling_accuracy": float(np.mean(accs)) if accs else None,
                "rolling_brier": float(np.mean(briers)) if briers else None,
                "accuracy": row["accuracy"],
                "brier": row["brier"],
                "n": row["n"],
                "method": "walk-forward",
            })
    return scores, curves
