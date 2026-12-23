from __future__ import annotations

from typing import Any

from ecis.depth.embedding_drift import monitor_embedding_drift
from ecis.prediction.decay_watch import watch_decay
from ecis.scoring.drift import check_drift, psi

FRESHNESS_THRESHOLD = 0.55
MODELS = ("ecis-ensemble", "trees", "lstm", "tft")


def _clip01(x: float) -> float:
    return float(max(0.0, min(1.0, x)))


def composite(
    psi_v: float = 0.0,
    decay: float = 0.0,
    embed: float = 0.0,
    age_quarters: float = 0.0,
) -> float:
    psi_n = _clip01(psi_v / 0.25)
    decay_n = _clip01(decay)
    embed_n = _clip01(embed)
    age_n = _clip01(age_quarters / 8.0)
    return 1.0 - (0.35 * psi_n + 0.35 * decay_n + 0.20 * embed_n + 0.10 * age_n)


def _live_signals() -> dict[str, float]:
    psi_v = 0.0
    decay = 0.0
    embed = 0.0
    try:
        report = check_drift()
        vals = [float(r["psi"]) for r in report.get("features") or [] if r.get("psi") is not None]
        psi_v = max(vals) if vals else 0.0
    except Exception:
        pass
    try:
        decay_rep = watch_decay()
        alerts = decay_rep.get("alerts") or []
        decay = 0.4 if alerts else 0.0
        if decay_rep.get("retrain"):
            decay = 0.8
    except Exception:
        pass
    try:
        rows = monitor_embedding_drift()
        if rows:
            embed = float(rows[-1].get("centroid_drift") or 0.0)
    except Exception:
        pass
    return {"psi": psi_v, "decay": decay, "embed": embed, "age_quarters": 1.0}


def score_freshness(
    *,
    models: tuple[str, ...] = MODELS,
    signals: dict[str, Any] | None = None,
    threshold: float = FRESHNESS_THRESHOLD,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (per-model scores, retrain recommendations). Extra `signals` skip live drift jobs."""
    live = dict(signals) if signals is not None else _live_signals()
    scores = []
    recs = []
    for name in models:
        psi_v = float(live.get("psi", 0.0))
        decay = float(live.get("decay", 0.0))
        embed = float(live.get("embed", 0.0))
        age = float(live.get("age_quarters", 0.0))
        fresh = composite(psi_v, decay, embed, age)
        reasons = []
        if psi_v >= 0.2:
            reasons.append("concept-drift")
        if decay >= 0.3:
            reasons.append("prediction-decay")
        if embed >= 0.25:
            reasons.append("embedding-drift")
        if age >= 6:
            reasons.append("weights")
        recommend = int(fresh < threshold)
        scores.append({
            "model": name,
            "freshness": fresh,
            "psi": psi_v,
            "decay": decay,
            "embed_drift": embed,
            "age_quarters": age,
            "threshold": threshold,
            "recommend_retrain": recommend,
            "reasons": ",".join(reasons) or "ok",
            "method": "freshness",
        })
        if recommend:
            recs.append({
                "model": name,
                "freshness": fresh,
                "threshold": threshold,
                "reasons": ",".join(reasons),
                "severity": "critical" if fresh < 0.35 else "warning",
                "message": f"{name} freshness {fresh:.2f} below {threshold:.2f} ({','.join(reasons) or 'composite'})",
                "method": "retrain",
            })
    return scores, recs


def psi_split(expected: list[float], actual: list[float]) -> float:
    return psi(expected, actual)
