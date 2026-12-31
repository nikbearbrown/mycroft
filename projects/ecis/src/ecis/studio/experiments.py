from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from ecis.analytics.store import fetch_table


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _safe_table(name: str) -> list[dict[str, Any]]:
    try:
        return fetch_table(name, limit=200)
    except Exception:
        return []


def snapshot_metrics() -> dict[str, Any]:
    wf = _safe_table("walkforward_scores")
    impact = _safe_table("component_impact")
    board = _safe_table("consensus_leaderboard")
    acc = [r.get("accuracy") for r in wf if r.get("accuracy") is not None]
    brier = [r.get("brier") for r in wf if r.get("brier") is not None]
    return {
        "walkforward_accuracy": (sum(acc) / len(acc)) if acc else None,
        "walkforward_brier": (sum(brier) / len(brier)) if brier else None,
        "n_walkforward": len(wf),
        "top_component": (impact[0].get("component") if impact else None),
        "consensus_delta": next((r.get("delta_accuracy") for r in board if r.get("source") == "ecis"), None),
    }


def log_experiment(
    name: str,
    *,
    model_version: str = "rev-v1",
    hyperparams: dict[str, Any] | None = None,
    metrics: dict[str, Any] | None = None,
    data_snapshot: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    mets = dict(snapshot_metrics())
    mets.update(metrics or {})
    return {
        "name": name,
        "model_version": model_version,
        "hyperparams_json": json.dumps(hyperparams or {}),
        "metrics_json": json.dumps(mets),
        "data_snapshot": data_snapshot or "revision_features",
        "walkforward_accuracy": mets.get("walkforward_accuracy"),
        "walkforward_brier": mets.get("walkforward_brier"),
        "notes": notes,
        "run_at": _now(),
        "method": "experiment",
    }


def compare_experiments(a: dict[str, Any], b: dict[str, Any]) -> list[dict[str, Any]]:
    def parse(row: dict[str, Any]) -> dict[str, Any]:
        raw = row.get("metrics_json") or row.get("metrics") or {}
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except Exception:
                raw = {}
        out = dict(raw)
        for key in ("walkforward_accuracy", "walkforward_brier"):
            if row.get(key) is not None:
                out[key] = row[key]
        return out

    ma, mb = parse(a), parse(b)
    keys = sorted(set(ma) | set(mb))
    rows = []
    for key in keys:
        va, vb = ma.get(key), mb.get(key)
        delta = None
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            delta = float(vb) - float(va)
        rows.append({
            "metric": key,
            "experiment_a": a.get("name"),
            "experiment_b": b.get("name"),
            "value_a": va,
            "value_b": vb,
            "delta": delta,
            "method": "experiment-compare",
        })
    return rows
