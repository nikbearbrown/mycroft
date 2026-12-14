from __future__ import annotations

import os
from typing import Any

_SEND = os.getenv("ALERT_SEND", "").lower() in {"1", "true", "yes"}
WEBHOOK = os.getenv("ALERT_WEBHOOK_URL", "")


def _link(event: dict[str, Any]) -> str:
    kind = event.get("alert_type") or "alert"
    tkr = event.get("ticker") or ""
    return f"/attention?table=alert_events&type={kind}&ticker={tkr}"


def deliver(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for event in events:
        if int(event.get("suppressed") or 0):
            continue
        base = {
            "alert_type": event.get("alert_type"),
            "ticker": event.get("ticker"),
            "severity": event.get("severity"),
            "message": event.get("message"),
            "deep_link": _link(event),
            "method": "notify",
        }
        out.append({**base, "channel": "dashboard", "status": "delivered", "frequency": "realtime"})
        if (event.get("severity") or "") == "critical":
            out.append({
                **base,
                "channel": "email",
                "status": "sent" if _SEND else "queued",
                "frequency": "immediate",
            })
        else:
            out.append({
                **base,
                "channel": "email",
                "status": "queued",
                "frequency": "daily",
            })
        if WEBHOOK:
            out.append({
                **base,
                "channel": "webhook",
                "status": "sent" if _SEND else "skipped",
                "frequency": "immediate",
            })
    return out
