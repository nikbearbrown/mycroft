"""PPO stand-in that picks triangulator weight mixes from prediction context."""

from __future__ import annotations

import json
from typing import Any

import numpy as np

from ecis.analytics.store import fetch_table
from ecis.guidance_models.revision_features import FEATURE_NAMES, build_revision_rows, normalize_vectors
DIMS = ("reader", "model", "speaker", "quality", "section")
CLIP = 0.2


def _softmax(z: np.ndarray) -> np.ndarray:
    z = z - np.max(z)
    e = np.exp(np.clip(z, -20, 20))
    return e / (e.sum() or 1.0)


def _context(row: dict[str, Any], contradiction: float = 0.0, uncertainty: float = 0.0) -> np.ndarray:
    vec = list(row.get("vector") or [0.0] * len(FEATURE_NAMES))
    hedge = float(vec[0]) if vec else 0.0
    mood = float(vec[8]) if len(vec) > 8 else 0.0
    return np.array([mood, contradiction, uncertainty, hedge], dtype=float)


def _bucket(state: np.ndarray) -> str:
    mood, contra, unc, hedge = state
    if unc >= 0.5 or contra >= 0.5:
        return "high_uncertainty"
    if mood < 0 or hedge >= 0.4:
        return "bearish"
    return "stable"


def fit_ppo(rows: list[dict[str, Any]], n_epochs: int = 30) -> np.ndarray:
    """Policy logits W (5 x 4): softmax(W @ state) are the five triangulator weights."""
    w = np.zeros((len(DIMS), 4))
    labelled = [r for r in rows if r.get("target") is not None]
    if not labelled:
        w[:, 0] = 0.2
        return w
    lr = 0.08
    for _ in range(n_epochs):
        for row in labelled:
            state = _context(row, float(row.get("contradiction") or 0), float(row.get("uncertainty") or 0))
            old = _softmax(w @ state)
            bucket = _bucket(state)
            target = np.array({
                "high_uncertainty": [0.15, 0.10, 0.20, 0.30, 0.25],
                "bearish": [0.22, 0.18, 0.20, 0.22, 0.18],
                "stable": [0.18, 0.32, 0.18, 0.16, 0.16],
            }[bucket], dtype=float)
            p = float(row.get("direction_prob") or 0.5)
            y = int(row["target"])
            skill = 1.0 - min(1.0, (p - y) ** 2 / 0.25)
            ratio = 1.0
            clipped = np.clip(ratio, 1 - CLIP, 1 + CLIP)
            adv = skill - 0.5
            grad = np.outer((target - old) * clipped * adv, state)
            w += lr * grad
    return w


def policies_from_rows(rows: list[dict[str, Any]] | None = None, ticker: str | None = None) -> list[dict[str, Any]]:
    rows = normalize_vectors(list(rows) if rows is not None else build_revision_rows(ticker))
    contra: dict[tuple[str, str], float] = {}
    unc: dict[tuple[str, str], float] = {}
    try:
        for r in fetch_table("contradictions", limit=500):
            contra[((r.get("ticker") or "").upper(), r.get("quarter") or "")] = float(r.get("severity") or 0)
    except Exception:
        pass
    try:
        for r in fetch_table("uncertainty_ensemble", limit=500):
            unc[((r.get("ticker") or "").upper(), r.get("quarter") or "")] = float(r.get("n_high") or 0) / 5.0
    except Exception:
        pass
    for row in rows:
        key = ((row.get("ticker") or "").upper(), row.get("quarter") or "")
        row["contradiction"] = contra.get(key, 0.0)
        row["uncertainty"] = unc.get(key, 0.0)
    w = fit_ppo(rows)
    seen: dict[str, dict[str, Any]] = {}
    for row in rows:
        state = _context(row, float(row.get("contradiction") or 0), float(row.get("uncertainty") or 0))
        bucket = _bucket(state)
        weights = _softmax(w @ state)
        y = row.get("target")
        p = float(row.get("direction_prob") or 0.5)
        brier = None if y is None else float((p - int(y)) ** 2)
        prev = seen.get(bucket) or {"n": 0}
        seen[bucket] = {
            "context": bucket,
            "weights": json.dumps({DIMS[i]: round(float(weights[i]), 4) for i in range(len(DIMS))}),
            "reader": float(weights[0]),
            "model": float(weights[1]),
            "speaker": float(weights[2]),
            "quality": float(weights[3]),
            "section": float(weights[4]),
            "reward": None if brier is None else 1.0 - brier,
            "n": int(prev.get("n") or 0) + 1,
            "method": "numpy-ppo",
        }
    return list(seen.values())
