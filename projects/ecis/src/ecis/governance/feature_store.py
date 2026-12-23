from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from ecis.analytics.store import fetch_table, replace_rows
from ecis.guidance_models.revision_features import FEATURE_NAMES, FEATURE_VERSION, build_revision_rows

PIPELINE = "revision_features.build_revision_rows"
COMPAT = "revision,trees,lstm,tft,multitask,gnn"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _digest(vector: list[float]) -> str:
    blob = json.dumps([round(float(x), 6) for x in vector], separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def snapshot(
    ticker: str | None = None,
    rows: list[dict[str, Any]] | None = None,
    *,
    version: str | None = None,
    generated_at: str | None = None,
) -> list[dict[str, Any]]:
    source = list(rows) if rows is not None else build_revision_rows(ticker)
    ver = version or FEATURE_VERSION
    stamp = generated_at or _now()
    latest_q = max((r.get("quarter") or "") for r in source) if source else ""
    out = []
    for row in source:
        vec = [float(x) for x in (row.get("vector") or [])]
        q = row.get("quarter") or ""
        out.append({
            "ticker": (row.get("ticker") or "").upper(),
            "quarter": q,
            "feature_version": ver,
            "pipeline_version": PIPELINE,
            "generated_at": stamp,
            "source_signals": row.get("source_signals") or f"{row.get('ticker')}:{q}",
            "model_compat": row.get("model_compat") or COMPAT,
            "vector_json": json.dumps(vec),
            "vector_hash": _digest(vec),
            "n_features": len(vec) or len(FEATURE_NAMES),
            "active": 1,
            "method": "feature-store",
        })
    return out


def get_vector(
    stored: list[dict[str, Any]],
    ticker: str,
    quarter: str,
    version: str | None = None,
) -> list[float] | None:
    tkr = ticker.upper()
    cands = [
        r for r in stored
        if (r.get("ticker") or "").upper() == tkr and r.get("quarter") == quarter
        and (version is None or r.get("feature_version") == version)
        and int(r.get("active") or 0) == 1
    ]
    if not cands and version is not None:
        cands = [
            r for r in stored
            if (r.get("ticker") or "").upper() == tkr and r.get("quarter") == quarter
            and r.get("feature_version") == version
        ]
    if not cands:
        return None
    row = cands[-1]
    raw = row.get("vector_json") or row.get("vector") or "[]"
    if isinstance(raw, list):
        return [float(x) for x in raw]
    return [float(x) for x in json.loads(raw)]


def rollback(
    stored: list[dict[str, Any]],
    to_version: str,
    *,
    reason: str = "pipeline-regression",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Mark `to_version` active and deactivate later versions. Log the rollback."""
    restored = []
    for row in stored:
        copy = dict(row)
        if copy.get("feature_version") == to_version:
            copy["active"] = 1
        else:
            copy["active"] = 0
        restored.append(copy)
    log = [{
        "from_version": ",".join(sorted({r.get("feature_version") or "" for r in stored if int(r.get("active") or 0)} - {to_version})) or "current",
        "to_version": to_version,
        "n": sum(1 for r in restored if int(r.get("active") or 0)),
        "reason": reason,
        "method": "feature-rollback",
    }]
    return restored, log


def persist_vectors(rows: list[dict[str, Any]]) -> int:
    return replace_rows(
        "feature_vectors",
        rows,
        (
            "ticker", "quarter", "feature_version", "pipeline_version", "generated_at",
            "source_signals", "model_compat", "vector_json", "vector_hash",
            "n_features", "active", "method",
        ),
    )


def load_vectors() -> list[dict[str, Any]]:
    try:
        return fetch_table("feature_vectors", limit=5000)
    except Exception:
        return []
