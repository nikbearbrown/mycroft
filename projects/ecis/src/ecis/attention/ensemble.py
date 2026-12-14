"""Compare conformal, MC dropout, ensemble disagreement, BNN, and GP; meta-abstain when they agree."""

from __future__ import annotations

from typing import Any

from ecis.analytics.store import fetch_table
from ecis.intelligence.conformal import conformal_intervals
from ecis.intelligence.disagreement import ensemble_disagreement
from ecis.intelligence.dropout import mc_dropout

WIDTH_HIGH = 0.35
VAR_HIGH = 0.04
DIS_HIGH = 0.18


def _index(rows: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        key = ((row.get("ticker") or "").upper(), row.get("quarter") or "")
        if key[0]:
            out[key] = row
    return out


def _load(name: str, fallback) -> list[dict[str, Any]]:
    try:
        rows = fetch_table(name, limit=500)
        if rows:
            return rows
    except Exception:
        pass
    try:
        return fallback() or []
    except Exception:
        return []


def _high(method: str, row: dict[str, Any] | None) -> int:
    if not row:
        return 0
    if method == "conformal":
        return int(float(row.get("width") or 0) > WIDTH_HIGH)
    if method == "dropout":
        return int(float(row.get("variance") or 0) > VAR_HIGH)
    if method == "disagreement":
        return int(float(row.get("disagreement") or row.get("stdev") or 0) > DIS_HIGH)
    if method in {"bnn", "gp"}:
        return int(float(row.get("width") or 0) > WIDTH_HIGH)
    return 0


def _covered(row: dict[str, Any] | None, actual: Any) -> int | None:
    if row is None or actual is None:
        return None
    try:
        a = float(actual)
        return int(float(row.get("lower") or 0) <= a <= float(row.get("upper") or 1))
    except (TypeError, ValueError):
        return None


def compare_uncertainty(
    bnn: list[dict[str, Any]] | None = None,
    gp: list[dict[str, Any]] | None = None,
    ticker: str | None = None,
) -> list[dict[str, Any]]:
    conf = _load("prediction_intervals", lambda: conformal_intervals(ticker))
    drop = _load("mc_dropout", lambda: mc_dropout(ticker))
    dis = _load("ensemble_disagreement", lambda: ensemble_disagreement(ticker))
    bnn = bnn or []
    gp = gp or []
    ci, di, ei, bi, gi = _index(conf), _index(drop), _index(dis), _index(bnn), _index(gp)
    keys = sorted(set(ci) | set(di) | set(ei) | set(bi) | set(gi))
    out = []
    for key in keys:
        if ticker and key[0] != ticker.upper():
            continue
        c, d, e, b, g = ci.get(key), di.get(key), ei.get(key), bi.get(key), gi.get(key)
        flags = {
            "conformal": _high("conformal", c),
            "dropout": _high("dropout", d),
            "disagreement": _high("disagreement", e),
            "bnn": _high("bnn", b),
            "gp": _high("gp", g),
        }
        n_high = sum(flags.values())
        widths = [float(r["width"]) for r in (c, b, g) if r and r.get("width") is not None]
        actual = (b or g or c or {}).get("actual")
        covers = [v for v in (_covered(c, actual), _covered(b, actual), _covered(g, actual)) if v is not None]
        out.append({
            "ticker": key[0],
            "quarter": key[1],
            "conformal_width": None if not c else c.get("width"),
            "dropout_variance": None if not d else d.get("variance"),
            "disagreement": None if not e else e.get("disagreement") or e.get("stdev"),
            "bnn_width": None if not b else b.get("width"),
            "gp_width": None if not g else g.get("width"),
            "n_high": n_high,
            "meta_abstain": int(n_high >= 2),
            "sharpness": (sum(widths) / len(widths)) if widths else None,
            "coverage": (sum(covers) / len(covers)) if covers else None,
            "actual": actual,
            "method": "meta-uncertainty",
            **{f"flag_{k}": v for k, v in flags.items()},
        })
    return out
