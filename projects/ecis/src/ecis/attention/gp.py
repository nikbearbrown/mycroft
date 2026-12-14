from __future__ import annotations

from typing import Any

import numpy as np

from ecis.guidance_models.revision_features import build_revision_rows, normalize_vectors


def matern52(xa: np.ndarray, xb: np.ndarray, length: np.ndarray, sigma: float = 1.0) -> np.ndarray:
    diff = (xa[:, None, :] - xb[None, :, :]) / np.maximum(length, 1e-6)
    r = np.sqrt(np.sum(diff ** 2, axis=-1) + 1e-12)
    s5 = np.sqrt(5.0) * r
    return (sigma ** 2) * (1.0 + s5 + (5.0 / 3.0) * r ** 2) * np.exp(-s5)


def fit_gp(X: np.ndarray, y: np.ndarray, noise: float = 0.12) -> dict[str, Any]:
    n, d = X.shape
    length = np.std(X, axis=0)
    length = np.where(length < 1e-6, 1.0, length)
    k = matern52(X, X, length) + noise * np.eye(n)
    try:
        alpha = np.linalg.solve(k, y)
        chol = True
    except np.linalg.LinAlgError:
        alpha = np.linalg.pinv(k) @ y
        chol = False
    return {"X": X, "y": y, "alpha": alpha, "K": k, "length": length, "noise": noise, "stable": chol}


def predict_gp(model: dict[str, Any], X_star: np.ndarray) -> list[dict[str, float]]:
    xs = np.asarray(X_star, dtype=float)
    train = model["X"]
    length = model["length"]
    k_star = matern52(train, xs, length)
    k_ss = matern52(xs, xs, length)
    mean = k_star.T @ model["alpha"]
    try:
        v = np.linalg.solve(model["K"], k_star)
    except np.linalg.LinAlgError:
        v = np.linalg.pinv(model["K"]) @ k_star
    var = np.diag(k_ss) - np.sum(k_star * v, axis=0)
    var = np.maximum(var, 1e-6)
    out = []
    for i in range(len(xs)):
        m = float(np.clip(mean[i], 0.0, 1.0))
        sd = float(np.sqrt(var[i]))
        lo = float(np.clip(m - 1.64 * sd, 0.0, 1.0))
        hi = float(np.clip(m + 1.64 * sd, 0.0, 1.0))
        out.append({
            "probability": m,
            "lower": lo,
            "upper": max(hi, lo),
            "width": max(hi, lo) - lo,
            "variance": float(var[i]),
        })
    return out


def score_gp(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows = normalize_vectors(list(rows) if rows is not None else build_revision_rows(ticker))
    labelled = [r for r in rows if r.get("target") is not None and r.get("vector")]
    if len(labelled) < 2:
        return []
    X = np.array([r["vector"] for r in labelled], dtype=float)
    y = np.array([int(r["target"]) for r in labelled], dtype=float)
    model = fit_gp(X, y)
    all_x = np.array([r["vector"] for r in rows], dtype=float)
    preds = predict_gp(model, all_x)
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
            "method": "numpy-gp",
        })
    return out
