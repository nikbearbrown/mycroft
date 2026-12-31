from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from ecis.analytics.store import append_rows, fetch_table

TAGS = ("confirmed correct", "false positive", "investigate", "note")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def add_annotation(
    *,
    target_type: str,
    target_id: str,
    ticker: str | None = None,
    quarter: str | None = None,
    tag: str = "note",
    note: str = "",
    excerpt: str = "",
    author: str = "local",
) -> dict[str, Any]:
    label = tag if tag in TAGS else "note"
    return {
        "target_type": target_type,
        "target_id": str(target_id),
        "ticker": (ticker or "").upper() or None,
        "quarter": quarter,
        "tag": label,
        "note": note,
        "excerpt": (excerpt or "")[:500],
        "author": author,
        "created_at": _now(),
        "method": "annotation",
    }


def persist_annotations(rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0
    return append_rows(
        "studio_annotations",
        rows,
        ("target_type", "target_id", "ticker", "quarter", "tag", "note", "excerpt", "author", "created_at", "method"),
    )


def list_annotations(ticker: str | None = None, tag: str | None = None) -> list[dict[str, Any]]:
    try:
        rows = fetch_table("studio_annotations", limit=2000)
    except Exception:
        return []
    out = []
    for row in rows:
        if ticker and (row.get("ticker") or "").upper() != ticker.upper():
            continue
        if tag and row.get("tag") != tag:
            continue
        out.append(row)
    return out


def false_positive_training_rows(rows: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    source = rows if rows is not None else list_annotations(tag="false positive")
    return [
        {
            "ticker": r.get("ticker"),
            "quarter": r.get("quarter"),
            "target_id": r.get("target_id"),
            "excerpt": r.get("excerpt") or r.get("note"),
            "source": "annotation",
            "method": "fp-training",
        }
        for r in source
        if r.get("tag") == "false positive"
    ]
