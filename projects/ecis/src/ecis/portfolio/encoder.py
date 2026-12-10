"""Shared-encoder multi-task model: direction, magnitude, and timing heads."""

from __future__ import annotations

import os
from collections import defaultdict
from typing import Any

import numpy as np

from ecis.guidance_models.revision_features import build_revision_rows, normalize_vectors

_LOAD = os.getenv("PORTFOLIO_LOAD_TORCH", "").lower() in {"1", "true", "yes"}
HIDDEN = 8
DIR_MAP = {"raised": 1.0, "maintained": 0.0, "lowered": -1.0}


def _sig(z: np.ndarray | float) -> np.ndarray | float:
    z = np.clip(z, -20, 20)
    return 1.0 / (1.0 + np.exp(-z))


def attach_targets(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_tkr: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_tkr[(row.get("ticker") or "").upper()].append(row)
    out = []
    for items in by_tkr.values():
        items = sorted(items, key=lambda r: r.get("quarter") or "")
        for i, row in enumerate(items):
            copy = dict(row)
            nxt = items[i + 1] if i + 1 < len(items) else None
            cur_d = DIR_MAP.get(row.get("current_direction") or "", 0.0)
            nxt_d = DIR_MAP.get((nxt or {}).get("current_direction") or "", cur_d)
            copy["y_direction"] = row.get("target")
            copy["y_magnitude"] = abs(nxt_d - cur_d) if nxt is not None else None
            timing = None
            if copy["y_direction"] is not None:
                timing = 8.0
                for j, later in enumerate(items[i + 1 :], start=1):
                    changed = later.get("current_direction") and later.get("current_direction") != row.get("current_direction")
                    if later.get("target") == 1 or changed:
                        timing = float(j)
                        break
            copy["y_timing"] = timing
            out.append(copy)
    return out


def fit_multitask(
    X: np.ndarray,
    y_dir: np.ndarray,
    y_mag: np.ndarray,
    y_time: np.ndarray,
    mask: dict[str, np.ndarray],
) -> dict[str, np.ndarray]:
    n, d = X.shape
    hid = min(HIDDEN, max(d, 4))
    rng = np.random.default_rng(4)
    w = rng.normal(0, 0.2, (d, hid))
    wd = rng.normal(0, 0.1, hid)
    wm = rng.normal(0, 0.1, hid)
    wt = rng.normal(0, 0.1, hid)
    bd = bm = bt = 0.0
    lr = 0.06
    for _ in range(50):
        h = np.tanh(X @ w)
        p = np.asarray(_sig(h @ wd + bd), dtype=float)
        mag = h @ wm + bm
        tim = np.maximum(h @ wt + bt, 0.0)
        dh = np.zeros_like(h)
        if mask["dir"].any():
            err = (p - y_dir) * mask["dir"]
            wd -= lr * (h.T @ err) / max(mask["dir"].sum(), 1)
            bd -= lr * float(np.mean(err))
            dh += np.outer(err, wd)
        if mask["mag"].any():
            err_m = (mag - y_mag) * mask["mag"]
            wm -= lr * (h.T @ err_m) / max(mask["mag"].sum(), 1)
            bm -= lr * float(np.mean(err_m))
            dh += np.outer(err_m, wm)
        if mask["time"].any():
            err_t = (tim - y_time) * mask["time"]
            wt -= lr * (h.T @ err_t) / max(mask["time"].sum(), 1)
            bt -= lr * float(np.mean(err_t))
            dh += np.outer(err_t, wt)
        dact = (1 - h ** 2) * dh
        w -= lr * (X.T @ dact) / max(n, 1)
    return {"w": w, "wd": wd, "wm": wm, "wt": wt, "bd": bd, "bm": bm, "bt": bt}


def predict_multitask(X: np.ndarray, model: dict[str, Any]) -> list[dict[str, float]]:
    h = np.tanh(X @ model["w"])
    p = np.asarray(_sig(h @ model["wd"] + model["bd"]), dtype=float)
    mag = np.clip(h @ model["wm"] + model["bm"], 0.0, 2.0)
    tim = np.clip(h @ model["wt"] + model["bt"], 0.5, 8.0)
    return [
        {
            "direction_prob": float(p[i]),
            "direction_hat": int(p[i] >= 0.5),
            "magnitude": float(mag[i]),
            "timing": float(tim[i]),
        }
        for i in range(len(X))
    ]


def fit_single_task(X: np.ndarray, y: np.ndarray, mask: np.ndarray, kind: str) -> np.ndarray:
    w = np.zeros(X.shape[1] + 1)
    if not mask.any():
        return w
    xb = np.concatenate([X, np.ones((len(X), 1))], axis=1)
    lr = 0.08
    for _ in range(40):
        z = xb @ w
        if kind == "dir":
            err = (np.asarray(_sig(z), dtype=float) - y) * mask
        else:
            err = (z - y) * mask
        w -= lr * (xb.T @ err) / max(mask.sum(), 1)
    return w


def predict_single(X: np.ndarray, w: np.ndarray, kind: str) -> np.ndarray:
    xb = np.concatenate([X, np.ones((len(X), 1))], axis=1)
    z = xb @ w
    if kind == "dir":
        return np.asarray(_sig(z), dtype=float)
    return z


def score_multitask(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows = attach_targets(normalize_vectors(list(rows) if rows is not None else build_revision_rows(ticker)))
    if len(rows) < 2:
        return []
    X = np.array([r["vector"] for r in rows], dtype=float)
    y_dir = np.array([0.0 if r.get("y_direction") is None else float(r["y_direction"]) for r in rows])
    y_mag = np.array([0.0 if r.get("y_magnitude") is None else float(r["y_magnitude"]) for r in rows])
    y_time = np.array([4.0 if r.get("y_timing") is None else float(r["y_timing"]) for r in rows])
    mask = {
        "dir": np.array([r.get("y_direction") is not None for r in rows]),
        "mag": np.array([r.get("y_magnitude") is not None for r in rows]),
        "time": np.array([r.get("y_timing") is not None for r in rows]),
    }
    model = fit_multitask(X, y_dir, y_mag, y_time, mask)
    preds = predict_multitask(X, model)
    out = []
    for row, pred in zip(rows, preds):
        out.append({
            "ticker": (row.get("ticker") or "").upper(),
            "quarter": row.get("quarter"),
            "direction_prob": pred["direction_prob"],
            "direction_hat": pred["direction_hat"],
            "direction_actual": row.get("y_direction"),
            "magnitude": pred["magnitude"],
            "magnitude_actual": row.get("y_magnitude"),
            "timing": pred["timing"],
            "timing_actual": row.get("y_timing"),
            "method": "numpy-multitask",
        })
    return out
