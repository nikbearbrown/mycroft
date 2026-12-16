"""Numpy stand-ins for tree, LSTM, TFT, multi-task, and GNN used only on past folds."""

from __future__ import annotations

from typing import Any

import numpy as np

MODELS = ("trees", "lstm", "tft", "multitask", "gnn")


def _sig(z: np.ndarray | float) -> np.ndarray | float:
    z = np.clip(z, -20, 20)
    return 1.0 / (1.0 + np.exp(-z))


def fit_logistic(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    n, d = X.shape
    w = np.zeros(d + 1)
    xb = np.concatenate([X, np.ones((n, 1))], axis=1)
    lr = 0.08
    for _ in range(40):
        p = np.asarray(_sig(xb @ w), dtype=float)
        err = p - y
        w -= lr * (xb.T @ err) / max(n, 1)
    return w


def predict_logistic(X: np.ndarray, w: np.ndarray) -> np.ndarray:
    xb = np.concatenate([X, np.ones((len(X), 1))], axis=1)
    return np.asarray(_sig(xb @ w), dtype=float)


def _lag_vector(row: dict[str, Any], history: list[dict[str, Any]]) -> np.ndarray:
    tkr = (row.get("ticker") or "").upper()
    q = row.get("quarter") or ""
    earlier = [r for r in history if (r.get("ticker") or "").upper() == tkr and (r.get("quarter") or "") < q]
    if not earlier:
        return np.asarray(row["vector"], dtype=float)
    prev = max(earlier, key=lambda r: r.get("quarter") or "")
    return np.asarray(prev["vector"], dtype=float)


def features(rows: list[dict[str, Any]], kind: str, train: list[dict[str, Any]]) -> np.ndarray:
    """Build model features from `rows` using only `train` as history (no future quarters)."""
    X = np.array([r["vector"] for r in rows], dtype=float)
    if kind == "trees" or kind == "multitask":
        return X
    lags = np.array([_lag_vector(r, train) for r in rows], dtype=float)
    if kind == "lstm":
        return np.concatenate([X, lags], axis=1)
    if kind == "tft":
        return 0.7 * X + 0.3 * lags
    mean = np.mean(np.array([r["vector"] for r in train], dtype=float), axis=0) if train else np.zeros(X.shape[1])
    return 0.5 * X + 0.5 * mean


def fit_family(kind: str, train: list[dict[str, Any]]) -> np.ndarray:
    X = features(train, kind, train)
    y = np.array([int(r["target"]) for r in train], dtype=float)
    return fit_logistic(X, y)


def predict_family(kind: str, test: list[dict[str, Any]], train: list[dict[str, Any]], w: np.ndarray) -> np.ndarray:
    X = features(test, kind, train)
    return predict_logistic(X, w)
