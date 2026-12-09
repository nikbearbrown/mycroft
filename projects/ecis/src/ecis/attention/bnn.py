"""Mean-field Bayesian logistic net."""

from __future__ import annotations

import os
from typing import Any

import numpy as np

from ecis.guidance_models.revision_features import build_revision_rows, normalize_vectors

_LOAD = os.getenv("ATTENTION_LOAD_TORCH", "").lower() in {"1", "true", "yes"}
N_SAMPLES = 20


def _sig(z: np.ndarray | float) -> np.ndarray | float:
    z = np.clip(z, -20, 20)
    return 1.0 / (1.0 + np.exp(-z))


def fit_bnn(X: np.ndarray, y: np.ndarray, rng: np.random.Generator | None = None) -> tuple[np.ndarray, np.ndarray]:
    rng = rng or np.random.default_rng(5)
    n, d = X.shape
    xb = np.concatenate([X, np.ones((n, 1))], axis=1)
    mu = np.zeros(d + 1)
    lr = 0.08
    for _ in range(50):
        p = np.asarray(_sig(xb @ mu), dtype=float)
        err = p - y
        mu -= lr * (xb.T @ err) / max(n, 1)
        mu -= 0.01 * mu  # KL pull toward N(0, I)
    p = np.asarray(_sig(xb @ mu), dtype=float)
    resid = float(np.std(p - y) or 0.15)
    sigma = np.full(d + 1, max(resid, 0.05))
    sigma *= 1.0 + 0.1 * rng.random(d + 1)
    return mu, sigma


def predict_bnn(X: np.ndarray, mu: np.ndarray, sigma: np.ndarray, rng: np.random.Generator | None = None) -> list[dict[str, float]]:
    rng = rng or np.random.default_rng(5)
    xb = np.concatenate([X, np.ones((len(X), 1))], axis=1)
    draws = []
    for _ in range(N_SAMPLES):
        w = mu + sigma * rng.normal(0, 1, size=mu.shape)
        draws.append(np.asarray(_sig(xb @ w), dtype=float))
    P = np.vstack(draws)
    mean = P.mean(axis=0)
    lo = np.percentile(P, 5, axis=0)
    hi = np.percentile(P, 95, axis=0)
    out = []
    for i in range(len(X)):
        out.append({
            "probability": float(mean[i]),
            "lower": float(lo[i]),
            "upper": float(hi[i]),
            "width": float(hi[i] - lo[i]),
            "variance": float(P[:, i].var()),
        })
    return out


def score_bnn(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows = normalize_vectors(list(rows) if rows is not None else build_revision_rows(ticker))
    if len(rows) < 2:
        return []
    X = np.array([r["vector"] for r in rows], dtype=float)
    labelled = [(i, int(r["target"])) for i, r in enumerate(rows) if r.get("target") is not None]
    if labelled:
        idx, ys = zip(*labelled)
        mu, sigma = fit_bnn(X[list(idx)], np.array(ys, dtype=float))
    else:
        mu = np.zeros(X.shape[1] + 1)
        sigma = np.full(X.shape[1] + 1, 0.2)
    preds = predict_bnn(X, mu, sigma)
    out = []
    for row, pred in zip(rows, preds):
        p = pred["probability"]
        out.append({
            "ticker": (row.get("ticker") or "").upper(),
            "quarter": row.get("quarter"),
            "probability": p,
            "predicted": int(p >= 0.5),
            "actual": row.get("target"),
            "lower": pred["lower"],
            "upper": pred["upper"],
            "width": pred["width"],
            "variance": pred["variance"],
            "method": "numpy-bnn",
        })
    return out
