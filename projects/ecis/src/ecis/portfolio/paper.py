"""Walk-forward paper trading on historical predictions."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ecis.analytics.features import quarter_key
from ecis.db.init_db import get_connection
from ecis.portfolio.sizing import size_positions


def _excess_map() -> dict[tuple[str, str], float]:
    out: dict[tuple[str, str], list[float]] = defaultdict(list)
    try:
        conn_s = get_connection("signals")
        sigs = {
            r["signal_id"]: ((r["ticker"] or "").upper(), r["transcript_date"])
            for r in conn_s.execute("SELECT signal_id, ticker, transcript_date FROM signals").fetchall()
        }
        conn_s.close()
        conn_o = get_connection("outcomes")
        rows = conn_o.execute(
            "SELECT signal_id, transcript_date, sector_excess_return, excess_return FROM outcomes"
        ).fetchall()
        conn_o.close()
        for row in rows:
            tkr, day = sigs.get(row["signal_id"], ("", row["transcript_date"]))
            if not tkr:
                continue
            q = quarter_key(day or row["transcript_date"])
            val = row["sector_excess_return"]
            if val is None:
                val = row["excess_return"]
            if val is not None:
                out[(tkr, q)].append(float(val))
    except Exception:
        pass
    return {k: sum(v) / len(v) for k, v in out.items() if v}


def paper_trade(positions: list[dict[str, Any]] | None = None, ticker: str | None = None) -> list[dict[str, Any]]:
    pos = list(positions) if positions is not None else size_positions(ticker=ticker)
    excess = _excess_map()
    by_q: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in pos:
        by_q[row.get("quarter") or ""].append(row)
    equity_cw = 1.0
    equity_eq = 1.0
    equity_etf = 1.0
    curve = []
    peak = 1.0
    for q in sorted(by_q):
        items = by_q[q]
        r_cw = 0.0
        r_eq = 0.0
        r_etf = 0.0
        for row in items:
            key = (row["ticker"], q)
            ex = excess.get(key)
            if ex is None:
                actual = row.get("direction_actual")
                hat = row.get("direction_hat")
                if actual is None:
                    ex = 0.0
                else:
                    ex = 0.02 if int(hat or 0) == int(actual) else -0.01
            r_cw += float(row.get("size") or 0) * ex
            r_eq += float(row.get("equal_weight") or 0) * ex
            r_etf += ex / max(len(items), 1)
        equity_cw *= 1.0 + r_cw
        equity_eq *= 1.0 + r_eq
        equity_etf *= 1.0 + r_etf
        peak = max(peak, equity_cw)
        curve.append({
            "quarter": q,
            "ret_cw": r_cw,
            "ret_equal": r_eq,
            "ret_etf": r_etf,
            "equity_cw": equity_cw,
            "equity_equal": equity_eq,
            "equity_etf": equity_etf,
            "drawdown": equity_cw / peak - 1.0,
            "n_positions": len(items),
            "method": "walk-forward",
        })
    return curve
