"""Gold-label storage: append-only JSONL events, rebuilt into per-document state.

Each line of ``data/gold/labels.jsonl`` is one event:

  {"event": "add",    "doc_id": ..., "item_id": ..., "labeler": ..., "ts": ..., "item": {...}}
  {"event": "delete", "doc_id": ..., "item_id": ..., "labeler": ..., "ts": ...}
  {"event": "status", "doc_id": ..., "status": "done" | "in_progress", "labeler": ..., "ts": ...}

Nothing is rewritten, so labelling can stop and resume at any point and every
change is auditable. ``load_state`` replays the events.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ecis.eval.build_dataset import GOLD_DIR

LABELS_PATH = GOLD_DIR / "labels.jsonl"

METRICS = [
    "revenue", "revenue_growth", "gross_margin", "operating_margin", "operating_income", "operating_expenses",
    "eps", "net_income", "ebitda", "free_cash_flow", "free_cash_flow_growth", "operating_cash_flow",
    "operating_cash_flow_growth", "capex", "tax_rate", "other_income", "interest_expense",
    "subscription_and_support_revenue", "subscription_and_support_revenue_growth", "crpo_growth",
    "same_store_sales", "organic_growth", "share_repurchases", "dividend", "diluted_shares", "other",
]
BASES = ["unspecified", "gaap", "non_gaap", "gaap_and_non_gaap"]
UNITS = ["USD billion", "USD million", "USD thousand", "USD", "%", "shares million", "x", "other"]
DIRECTIONS = ["initiated", "raised", "lowered", "maintained", "unknown"]
STATED = ["none", "raised", "lowered", "maintained"]
PERIOD_RE = re.compile(r"^(?:FY\d{4}|Q[1-4]-FY\d{4}|H[12]-FY\d{4})$")


@dataclass
class DocState:
    items: dict[str, dict[str, Any]] = field(default_factory=dict)
    status: str = "not_started"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_state(path: Path | None = None) -> dict[str, DocState]:
    path = path or LABELS_PATH
    state: dict[str, DocState] = {}
    if not path.exists():
        return state
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        ev = json.loads(line)
        doc = state.setdefault(ev["doc_id"], DocState())
        if ev["event"] == "add":
            doc.items[ev["item_id"]] = ev["item"]
            if doc.status == "not_started":
                doc.status = "in_progress"
        elif ev["event"] == "delete":
            doc.items.pop(ev["item_id"], None)
        elif ev["event"] == "status":
            doc.status = ev["status"]
    return state


def _append(event: dict[str, Any], path: Path | None) -> None:
    path = path or LABELS_PATH  # resolved at call time (tests / tools may redirect it)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def validate_item(item: dict[str, Any], doc_text: str) -> list[str]:
    """Return a list of problems (empty if the item can be saved)."""
    errors = []
    q = item.get("quote") or ""
    if not q:
        errors.append("quote is empty")
    elif q not in doc_text:
        errors.append("quote is not an exact substring of the document")
    if item.get("metric") not in METRICS:
        errors.append("metric not in the list (use 'other' + notes)")
    if item.get("basis") not in BASES:
        errors.append("basis must be one of " + ", ".join(BASES))
    if not PERIOD_RE.match(item.get("period") or ""):
        errors.append("period must look like FY2027, Q3-FY2027 or H2-FY2027")
    lo, hi = item.get("low"), item.get("high")
    if not isinstance(lo, (int, float)) or not isinstance(hi, (int, float)):
        errors.append("low and high must be numbers")
    elif lo > hi:
        errors.append("low must be <= high")
    if item.get("unit") not in UNITS:
        errors.append("unit not in the list")
    if item.get("direction") not in DIRECTIONS:
        errors.append("direction must be one of " + ", ".join(DIRECTIONS))
    if item.get("kind") not in ("level", "delta"):
        errors.append("kind must be level or delta")
    return errors


def add_item(doc_id: str, item: dict[str, Any], labeler: str, path: Path | None = None) -> str:
    item_id = uuid.uuid4().hex[:12]
    _append({"event": "add", "doc_id": doc_id, "item_id": item_id, "labeler": labeler, "ts": _now(), "item": item}, path)
    return item_id


def delete_item(doc_id: str, item_id: str, labeler: str, path: Path | None = None) -> None:
    _append({"event": "delete", "doc_id": doc_id, "item_id": item_id, "labeler": labeler, "ts": _now()}, path)


def set_status(doc_id: str, status: str, labeler: str, path: Path | None = None) -> None:
    _append({"event": "status", "doc_id": doc_id, "status": status, "labeler": labeler, "ts": _now()}, path)


def load_manifest(path: Path | None = None) -> list[dict[str, Any]]:
    from ecis.eval.build_dataset import MANIFEST

    p = path or MANIFEST
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


# Candidate-number highlighting (a typing aid only; it does not judge what is guidance).
CANDIDATE_RE = re.compile(
    r"\$\s?\d[\d,]*(?:\.\d+)?\s*(?:billion|million|thousand|[BMK]\b)?"
    r"|\d[\d,]*(?:\.\d+)?\s?%"
    r"|\b\d+(?:\.\d+)?\s+basis\s+points\b"
    r"|\bplus\s+or\s+minus\b",
    re.IGNORECASE,
)


def highlight_html(text: str) -> str:
    """HTML-escape ``text`` and wrap candidate numbers in <mark>."""
    import html

    out, last = [], 0
    for m in CANDIDATE_RE.finditer(text):
        out.append(html.escape(text[last:m.start()]))
        out.append(f"<mark>{html.escape(m.group(0))}</mark>")
        last = m.end()
    out.append(html.escape(text[last:]))
    return "".join(out)
