"""Configurable alert rules, suppression, and event evaluation."""

from __future__ import annotations

from typing import Any

from ecis.analytics.store import fetch_table
from ecis.db.ticker_registry import get_ticker

ALERT_TYPES = (
    "contradiction",
    "ood",
    "spillover",
    "drift",
    "topic_shift",
    "abstention",
)

SEVERITY_RANK = {"info": 0, "warning": 1, "critical": 2}

DEFAULT_RULES: list[dict[str, Any]] = [
    {"alert_type": "contradiction", "ticker": None, "sector": None, "threshold": 0.7, "severity": "warning", "cooldown_quarters": 1, "enabled": 1},
    {"alert_type": "ood", "ticker": None, "sector": None, "threshold": 0.5, "severity": "warning", "cooldown_quarters": 1, "enabled": 1},
    {"alert_type": "spillover", "ticker": None, "sector": None, "threshold": 0.25, "severity": "info", "cooldown_quarters": 1, "enabled": 1},
    {"alert_type": "drift", "ticker": None, "sector": None, "threshold": 0.2, "severity": "warning", "cooldown_quarters": 2, "enabled": 1},
    {"alert_type": "topic_shift", "ticker": None, "sector": None, "threshold": 0.5, "severity": "critical", "cooldown_quarters": 1, "enabled": 1},
    {"alert_type": "topic_shift", "ticker": None, "sector": None, "threshold": 0.25, "severity": "info", "cooldown_quarters": 1, "enabled": 1},
    {"alert_type": "abstention", "ticker": None, "sector": None, "threshold": 0.5, "severity": "warning", "cooldown_quarters": 1, "enabled": 1},
]


def default_rules() -> list[dict[str, Any]]:
    return [dict(r, method="default") for r in DEFAULT_RULES]


def load_rules() -> list[dict[str, Any]]:
    try:
        rows = fetch_table("alert_rules", limit=200)
        if rows:
            return rows
    except Exception:
        pass
    return default_rules()


def _rule_for(rules: list[dict[str, Any]], alert_type: str, ticker: str | None, sector: str | None) -> dict[str, Any]:
    tkr = (ticker or "").upper() or None
    hits = [r for r in rules if r.get("alert_type") == alert_type and int(r.get("enabled") or 1)]
    for r in hits:
        if tkr and (r.get("ticker") or "").upper() == tkr:
            return r
    for r in hits:
        if sector and r.get("sector") == sector and not r.get("ticker"):
            return r
    for r in hits:
        if not r.get("ticker") and not r.get("sector"):
            return r
    return next((r for r in DEFAULT_RULES if r["alert_type"] == alert_type), DEFAULT_RULES[0])


def _sector(ticker: str) -> str | None:
    try:
        rec = get_ticker(ticker)
        return (rec or {}).get("sector")
    except Exception:
        return None


def _safe(name: str) -> list[dict[str, Any]]:
    try:
        return fetch_table(name, limit=500)
    except Exception:
        return []


def evaluate_rules(rules: list[dict[str, Any]] | None = None, extra: dict[str, list[dict[str, Any]]] | None = None) -> list[dict[str, Any]]:
    rules = rules if rules is not None else load_rules()
    extra = extra or {}
    events: list[dict[str, Any]] = []

    def _rows(key: str, table: str) -> list[dict[str, Any]]:
        if key in extra:
            return extra[key]
        return _safe(table)

    def _emit(alert_type: str, ticker: str | None, value: float, quarter: str | None, message: str, source: str) -> None:
        sector = _sector(ticker or "") if ticker else None
        rule = _rule_for(rules, alert_type, ticker, sector)
        if value < float(rule.get("threshold") or 0):
            return
        events.append({
            "alert_type": alert_type,
            "ticker": (ticker or "").upper() or None,
            "sector": sector,
            "quarter": quarter,
            "severity": rule.get("severity") or "info",
            "value": value,
            "threshold": float(rule.get("threshold") or 0),
            "message": message,
            "source_table": source,
            "cooldown_quarters": int(rule.get("cooldown_quarters") or 1),
            "suppressed": 0,
            "escalated": 0,
            "method": "rule",
        })

    n = max(len(abstain_rows), 1)
    n_abs = sum(1 for r in abstain_rows if int(r.get("abstain") or 0))
    rate = n_abs / n
    if abstain_rows:
        _emit("abstention", None, rate, None, f"Abstention rate {rate:.2f}", "selective_predictions")
    for row in abstain_rows:
        if int(row.get("abstain") or 0):
            _emit("abstention", row.get("ticker"), 1.0, row.get("quarter"),
                  "Selective prediction abstained", "selective_predictions")
    return events


def suppress_events(events: list[dict[str, Any]], existing: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    existing = existing or []
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    for row in existing:
        key = ((row.get("alert_type") or ""), (row.get("ticker") or "") )
        if not row.get("suppressed"):
            seen[key] = row
    out = []
    for event in events:
        key = ((event.get("alert_type") or ""), (event.get("ticker") or ""))
        prior = seen.get(key)
        copy = dict(event)
        if prior and not prior.get("escalated"):
            new_rank = SEVERITY_RANK.get(copy.get("severity") or "info", 0)
            old_rank = SEVERITY_RANK.get(prior.get("severity") or "info", 0)
            if new_rank > old_rank:
                copy["suppressed"] = 0
                copy["escalated"] = 1
            else:
                copy["suppressed"] = 1
                copy["escalated"] = 0
        else:
            copy["suppressed"] = int(copy.get("suppressed") or 0)
            copy["escalated"] = int(copy.get("escalated") or 0)
        if not copy.get("suppressed"):
            seen[key] = copy
        out.append(copy)
    return out
