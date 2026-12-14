"""Context-dependent attention over revision signal types."""

from __future__ import annotations

import json
import math
import os
from typing import Any

import numpy as np

from ecis.analytics.store import fetch_table
from ecis.guidance_models.revision_features import FEATURE_NAMES, build_revision_rows

_LOAD = os.getenv("ATTENTION_LOAD_TORCH", "").lower() in {"1", "true", "yes"}
HEDGE, DODGE, TONE, MOOD = 0, 4, 7, 8


def _sig(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, z))))


def _softmax(z: np.ndarray) -> np.ndarray:
    z = np.asarray(z, dtype=float)
    z = z - np.max(z)
    e = np.exp(np.clip(z, -20, 20))
    return e / (e.sum() or 1.0)


def context_bias(x: np.ndarray, contradiction: float = 0.0) -> np.ndarray:
    bias = np.zeros(len(FEATURE_NAMES), dtype=float)
    hedge = float(x[HEDGE]) if len(x) > HEDGE else 0.0
    mood = float(x[MOOD]) if len(x) > MOOD else 0.0
    if mood < 0 or hedge >= 0.4:
        bias[HEDGE] += 0.4
        bias[DODGE] += 0.35
        if len(x) > TONE:
            bias[TONE] -= 0.2
    if contradiction >= 0.5:
        bias[HEDGE] += 0.3
        bias[DODGE] += 0.3
        if len(x) > TONE:
            bias[TONE] -= 0.15
    return bias


def attention_weights(x: np.ndarray, w: np.ndarray, contradiction: float = 0.0) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    raw = w + 0.25 * np.tanh(x) + context_bias(x, contradiction)
    return _softmax(raw)


def _contradictions() -> dict[tuple[str, str], float]:
    out: dict[tuple[str, str], float] = {}
    try:
        for row in fetch_table("contradictions", limit=500):
            key = ((row.get("ticker") or "").upper(), row.get("quarter") or "")
            out[key] = max(out.get(key, 0.0), float(row.get("severity") or 0))
    except Exception:
        pass
    return out


def fit_attention(rows: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray, float]:
    dim = len(FEATURE_NAMES)
    w = np.ones(dim)
    beta = np.zeros(dim)
    b = 0.0
    labelled = [r for r in rows if r.get("target") is not None and r.get("vector")]
    if not labelled:
        return w, beta, b
    lr = 0.08
    for _ in range(40):
        for row in labelled:
            x = np.asarray(row["vector"], dtype=float)
            if len(x) != dim:
                continue
            a = attention_weights(x, w, float(row.get("contradiction") or 0))
            h = a * x
            p = _sig(float(h @ beta + b))
            err = p - int(row["target"])
            beta -= lr * err * h
            b -= lr * err
            w -= lr * err * a
    return w, beta, b


def score_attention(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows = list(rows) if rows is not None else build_revision_rows(ticker)
    contra = _contradictions()
    for row in rows:
        row["contradiction"] = contra.get(((row.get("ticker") or "").upper(), row.get("quarter") or ""), 0.0)
    w, beta, b = fit_attention(rows)
    out = []
    for row in rows:
        x = np.asarray(row.get("vector") or [0.0] * len(FEATURE_NAMES), dtype=float)
        if len(x) != len(FEATURE_NAMES):
            x = np.resize(x, len(FEATURE_NAMES))
        c = float(row.get("contradiction") or 0)
        a = attention_weights(x, w, c)
        h = a * x
        p = _sig(float(h @ beta + b))
        out.append({
            "ticker": (row.get("ticker") or "").upper(),
            "quarter": row.get("quarter"),
            "weights": json.dumps({FEATURE_NAMES[i]: round(float(a[i]), 4) for i in range(len(FEATURE_NAMES))}),
            "top_signal": FEATURE_NAMES[int(np.argmax(a))],
            "probability": p,
            "predicted": int(p >= 0.5),
            "actual": row.get("target"),
            "contradiction": c,
            "method": "numpy-attention",
        })
    return out
