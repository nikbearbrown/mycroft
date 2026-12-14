"""Multi-task vs single-task comparison on direction, magnitude, and timing."""

from __future__ import annotations

from typing import Any

import numpy as np

from ecis.guidance_models.revision_features import build_revision_rows, normalize_vectors
from ecis.portfolio.encoder import (
    attach_targets,
    fit_multitask,
    fit_single_task,
    predict_multitask,
    predict_single,
)
from ecis.scoring.metrics import brier_score


def _mse(pred: np.ndarray, y: np.ndarray, mask: np.ndarray) -> float | None:
    if not mask.any():
        return None
    return float(np.mean((pred[mask] - y[mask]) ** 2))


def _brier(pred: np.ndarray, y: np.ndarray, mask: np.ndarray) -> float | None:
    if not mask.any():
        return None
    return brier_score(pred[mask].tolist(), [int(v) for v in y[mask]])


def compare_multitask(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows = attach_targets(normalize_vectors(list(rows) if rows is not None else build_revision_rows(ticker)))
    if len(rows) < 3:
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
    mt = fit_multitask(X, y_dir, y_mag, y_time, mask)
    mt_pred = predict_multitask(X, mt)
    p_dir = np.array([p["direction_prob"] for p in mt_pred])
    p_mag = np.array([p["magnitude"] for p in mt_pred])
    p_time = np.array([p["timing"] for p in mt_pred])
    w_dir = fit_single_task(X, y_dir, mask["dir"], "dir")
    w_mag = fit_single_task(X, y_mag, mask["mag"], "reg")
    w_time = fit_single_task(X, y_time, mask["time"], "reg")
    s_dir = predict_single(X, w_dir, "dir")
    s_mag = predict_single(X, w_mag, "reg")
    s_time = predict_single(X, w_time, "reg")
    out = []
    for task, mt_v, st_v, y, m, kind in (
        ("direction", p_dir, s_dir, y_dir, mask["dir"], "brier"),
        ("magnitude", p_mag, s_mag, y_mag, mask["mag"], "mse"),
        ("timing", p_time, s_time, y_time, mask["time"], "mse"),
    ):
        if kind == "brier":
            multi = _brier(mt_v, y, m)
            single = _brier(st_v, y, m)
        else:
            multi = _mse(mt_v, y, m)
            single = _mse(st_v, y, m)
        delta = None if multi is None or single is None else single - multi
        out.append({
            "task": task,
            "metric": kind,
            "multitask": multi,
            "single_task": single,
            "delta": delta,
            "winner": "multitask" if delta is not None and delta > 0 else "single_task" if delta is not None else None,
            "n": int(m.sum()),
            "method": "mt-vs-st",
        })
    return out
