"""Persist attention, contrastive, BNN, GP, uncertainty ensemble, and alerts."""

from __future__ import annotations

from typing import Any

from ecis.analytics.store import append_rows, fetch_table, replace_rows
from ecis.attention.bnn import score_bnn
from ecis.attention.contrastive import contrastive_changes
from ecis.attention.ensemble import compare_uncertainty
from ecis.attention.gp import score_gp
from ecis.attention.notify import deliver
from ecis.attention.rules import default_rules, evaluate_rules, load_rules, suppress_events
from ecis.attention.weighting import score_attention


def refresh_attention(ticker: str | None = None) -> dict[str, Any]:
    attn = score_attention(ticker)
    contrast = contrastive_changes(ticker)
    bnn = score_bnn(ticker)
    gp = score_gp(ticker)
    ensemble = compare_uncertainty(bnn=bnn, gp=gp, ticker=ticker)

    try:
        existing_rules = fetch_table("alert_rules", limit=200)
    except Exception:
        existing_rules = []
    if existing_rules:
        rules = existing_rules
        n_rules = len(existing_rules)
    else:
        rules = default_rules()
        n_rules = replace_rows(
            "alert_rules",
            rules,
            ("alert_type", "ticker", "sector", "threshold", "severity", "cooldown_quarters", "enabled", "method"),
        )

    extra: dict[str, list[dict[str, Any]]] = {}
    if ensemble:
        extra["abstention"] = [
            {"ticker": r["ticker"], "quarter": r["quarter"], "abstain": r["meta_abstain"]}
            for r in ensemble
        ]
    raw_events = evaluate_rules(load_rules() if existing_rules else rules, extra=extra)
    try:
        prior = fetch_table("alert_events", limit=500)
    except Exception:
        prior = []
    events = suppress_events(raw_events, prior)
    notes = deliver(events)

    counts = {
        "attention_weights": replace_rows(
            "attention_weights",
            attn,
            ("ticker", "quarter", "weights", "top_signal", "probability", "predicted", "actual", "contradiction", "method"),
        ),
        "contrastive_changes": replace_rows(
            "contrastive_changes",
            contrast,
            ("ticker", "from_quarter", "to_quarter", "magnitude", "similar", "revised", "embedding", "method"),
        ),
        "bnn_predictions": replace_rows(
            "bnn_predictions",
            bnn,
            ("ticker", "quarter", "probability", "predicted", "actual", "lower", "upper", "width", "variance", "method"),
        ),
        "gp_predictions": replace_rows(
            "gp_predictions",
            gp,
            ("ticker", "quarter", "probability", "predicted", "actual", "lower", "upper", "width", "variance", "method"),
        ),
        "uncertainty_ensemble": replace_rows(
            "uncertainty_ensemble",
            ensemble,
            ("ticker", "quarter", "conformal_width", "dropout_variance", "disagreement",
             "bnn_width", "gp_width", "n_high", "meta_abstain", "sharpness", "coverage", "actual", "method"),
        ),
        "alert_rules": n_rules,
        "alert_events": append_rows(
            "alert_events",
            events,
            ("alert_type", "ticker", "sector", "quarter", "severity", "value", "threshold",
             "message", "source_table", "cooldown_quarters", "suppressed", "escalated", "method"),
        ),
        "alert_notifications": append_rows(
            "alert_notifications",
            notes,
            ("alert_type", "ticker", "severity", "message", "deep_link", "channel", "status", "frequency", "method"),
        ),
    }
    return {"ticker": ticker, "tables": counts, "n_alerts": sum(1 for e in events if not e.get("suppressed"))}
