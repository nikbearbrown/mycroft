from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np

from ecis.analytics.features import quarter_key
from ecis.db.init_db import get_connection
from ecis.db.ticker_registry import get_ticker
from ecis.guidance_models.revision_features import build_revision_rows

BULLISH = ("raise", "raising", "strong", "growth", "beat")
BEARISH = ("lower", "lowering", "weak", "decline", "miss")
HEDGING = ("may", "might", "approximately", "could")


def _bow(text: str) -> list[float]:
    tokens = (text or "").lower().split()
    vocab = list(BULLISH + BEARISH + HEDGING)
    return [float(sum(1 for t in tokens if t.startswith(w[:4]))) for w in vocab]


def _pca(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, dtype=float)
    if X.size == 0:
        return np.zeros((0, 2))
    X = X - X.mean(axis=0, keepdims=True)
    if X.shape[0] < 2 or X.shape[1] < 2:
        pad = np.zeros((X.shape[0], 2))
        pad[:, : min(2, X.shape[1])] = X[:, : min(2, X.shape[1])]
        return pad
    _, _, vt = np.linalg.svd(X, full_matrices=False)
    return X @ vt[:2].T


def _mds(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, dtype=float)
    n = len(X)
    if n < 2:
        return _pca(X)
    diff = X[:, None, :] - X[None, :, :]
    d2 = np.sum(diff * diff, axis=-1)
    j = np.eye(n) - np.ones((n, n)) / n
    b = -0.5 * j @ d2 @ j
    vals, vecs = np.linalg.eigh(b)
    idx = np.argsort(vals)[::-1][:2]
    return vecs[:, idx] * np.sqrt(np.clip(vals[idx], 0, None))


def _tsne(X: np.ndarray, seed: int = 7, steps: int = 25) -> np.ndarray:
    try:
        from sklearn.manifold import TSNE

        n = len(X)
        perp = max(2, min(30, n // 3))
        return TSNE(n_components=2, perplexity=perp, random_state=seed, init="pca").fit_transform(X)
    except Exception:
        pass
    y = _pca(X)
    rng = np.random.default_rng(seed)
    y = y + 0.02 * rng.normal(size=y.shape)
    for _ in range(steps):
        delta = y[:, None, :] - y[None, :, :]
        dist = np.sqrt(np.sum(delta * delta, axis=-1) + 1e-6)
        push = delta / dist[:, :, None] ** 2
        np.fill_diagonal(push[:, :, 0], 0.0)
        np.fill_diagonal(push[:, :, 1], 0.0)
        y = y + 0.01 * push.mean(axis=1) * (1.0 if len(X) <= 1 else min(4.0, len(X) / 8.0))
        y = y - y.mean(axis=0, keepdims=True)
    return y


def _umap(X: np.ndarray, seed: int = 7) -> np.ndarray:
    try:
        import umap

        n = max(len(X) - 1, 2)
        return umap.UMAP(n_components=2, n_neighbors=min(15, n), random_state=seed).fit_transform(X)
    except Exception:
        return _mds(X)


def _sector(ticker: str) -> str:
    try:
        rec = get_ticker(ticker)
        return (rec or {}).get("sector") or "AI"
    except Exception:
        return "AI"


def _quote_rows(ticker: str | None = None) -> list[dict[str, Any]]:
    conn = get_connection("signals")
    query = "SELECT ticker, transcript_date, supporting_quote, direction, hedging_index FROM signals"
    params: list[str] = []
    if ticker:
        query += " WHERE ticker = ?"
        params.append(ticker.upper())
    rows = [dict(r) for r in conn.execute(query, params).fetchall()]
    conn.close()
    by_q: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        q = quarter_key(row.get("transcript_date"))
        by_q[((row.get("ticker") or "").upper(), q)].append(row)
    out = []
    for (tkr, q), items in sorted(by_q.items()):
        quote = " ".join((i.get("supporting_quote") or "")[:200] for i in items[:4])
        dirs = [i.get("direction") or "maintained" for i in items]
        majority = max(set(dirs), key=dirs.count)
        out.append({
            "ticker": tkr,
            "quarter": q,
            "sector": _sector(tkr),
            "direction": majority,
            "hedging_index": sum(float(i.get("hedging_index") or 0) for i in items) / max(len(items), 1),
            "vector": _bow(quote),
            "quote": quote[:240],
        })
    return out


def project_embeddings(
    ticker: str | None = None,
    rows: list[dict[str, Any]] | None = None,
    *,
    method: str = "both",
    seed: int = 7,
) -> list[dict[str, Any]]:
    source = list(rows) if rows is not None else _quote_rows(ticker)
    if not source:
        for row in build_revision_rows(ticker):
            source.append({
                "ticker": row["ticker"],
                "quarter": row["quarter"],
                "sector": _sector(row["ticker"]),
                "direction": row.get("current_direction") or "maintained",
                "revision": row.get("target"),
                "vector": row["vector"],
                "quote": "",
            })
    if not source:
        return []
    X = np.array([r["vector"] for r in source], dtype=float)
    methods = ("tsne", "umap") if method == "both" else (method,)
    coords = {}
    if "tsne" in methods:
        coords["tsne"] = _tsne(X, seed=seed)
    if "umap" in methods:
        coords["umap"] = _umap(X, seed=seed)
    out = []
    for i, row in enumerate(source):
        for kind, xy in coords.items():
            out.append({
                "ticker": row.get("ticker"),
                "quarter": row.get("quarter"),
                "sector": row.get("sector") or "AI",
                "regime": row.get("regime") or row.get("direction") or "unknown",
                "revision": row.get("revision") if row.get("revision") is not None else row.get("direction"),
                "method": kind,
                "x": float(xy[i, 0]),
                "y": float(xy[i, 1]),
                "hover": f"{row.get('ticker')} {row.get('quarter')} {row.get('direction') or ''}",
                "seed": seed,
            })
    return out
