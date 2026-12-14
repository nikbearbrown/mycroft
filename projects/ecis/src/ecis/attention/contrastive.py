"""Contrastive change embeddings from consecutive-quarter transcript pairs."""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

import numpy as np

from ecis.guidance_models.revision_features import build_revision_rows, normalize_vectors


def change_magnitude(a: list[float] | np.ndarray, b: list[float] | np.ndarray) -> float:
    va = np.asarray(a, dtype=float)
    vb = np.asarray(b, dtype=float)
    n = min(len(va), len(vb))
    if n == 0:
        return 0.0
    return float(np.linalg.norm(vb[:n] - va[:n]))


def pair_quarters(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_tkr: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_tkr[(row.get("ticker") or "").upper()].append(row)
    out: list[dict[str, Any]] = []
    for tkr, items in by_tkr.items():
        items = sorted(items, key=lambda r: r.get("quarter") or "")
        for prev, cur in zip(items, items[1:]):
            mag = change_magnitude(prev.get("vector") or [], cur.get("vector") or [])
            revised = int(cur.get("target") or 0) if cur.get("target") is not None else int(
                (cur.get("current_direction") or "") != (prev.get("current_direction") or "")
            )
            va = np.asarray(prev.get("vector") or [0.0], dtype=float)
            vb = np.asarray(cur.get("vector") or [0.0], dtype=float)
            n = min(len(va), len(vb))
            delta = vb[:n] - va[:n]
            out.append({
                "ticker": tkr,
                "from_quarter": prev.get("quarter"),
                "to_quarter": cur.get("quarter"),
                "magnitude": mag,
                "similar": int(not revised),
                "revised": revised,
                "embedding": json.dumps([round(float(z), 4) for z in delta.tolist()[:9]]),
                "method": "numpy-contrastive",
            })
    return out


def contrastive_changes(ticker: str | None = None, rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows = normalize_vectors(list(rows) if rows is not None else build_revision_rows(ticker))
    return pair_quarters(rows)
