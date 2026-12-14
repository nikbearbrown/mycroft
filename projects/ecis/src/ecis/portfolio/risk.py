"""Sharpe, drawdown, Sortino, Calmar, and strategy comparison on simulated equity."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np

from ecis.portfolio.paper import paper_trade
from ecis.portfolio.sizing import size_positions


def _sharpe(rets: np.ndarray, periods: int = 4) -> float | None:
    if len(rets) < 2:
        return None
    sd = float(np.std(rets, ddof=1) or 0)
    if sd == 0:
        return None
    return float(np.mean(rets) / sd * np.sqrt(periods))


def _sortino(rets: np.ndarray, periods: int = 4) -> float | None:
    down = rets[rets < 0]
    if len(down) < 2:
        return None
    dd = float(np.std(down, ddof=1) or 0)
    if dd == 0:
        return None
    return float(np.mean(rets) / dd * np.sqrt(periods))


def _max_dd(equity: np.ndarray) -> float:
    if len(equity) == 0:
        return 0.0
    peak = np.maximum.accumulate(equity)
    dd = equity / np.where(peak == 0, 1.0, peak) - 1.0
    return float(np.min(dd))


def _calmar(rets: np.ndarray, maxdd: float, periods: int = 4) -> float | None:
    if maxdd == 0:
        return None
    ann = float(np.mean(rets) * periods) if len(rets) else 0.0
    return ann / abs(maxdd)


def summarize_risk(
    curve: list[dict[str, Any]] | None = None,
    positions: list[dict[str, Any]] | None = None,
    ticker: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    pos = list(positions) if positions is not None else size_positions(ticker=ticker)
    curve = list(curve) if curve is not None else paper_trade(pos)
    if not curve:
        return [], []
    rets = np.array([c.get("ret_cw") or 0.0 for c in curve], dtype=float)
    eq = np.array([c.get("equity_cw") or 1.0 for c in curve], dtype=float)
    rets_eq = np.array([c.get("ret_equal") or 0.0 for c in curve], dtype=float)
    rets_etf = np.array([c.get("ret_etf") or 0.0 for c in curve], dtype=float)
    wins = int((rets > 0).sum())
    losses = int((rets < 0).sum())
    sector_w: dict[str, float] = defaultdict(float)
    for row in pos:
        sector_w[row.get("sector") or "AI"] += abs(float(row.get("size") or 0))
    tot = sum(sector_w.values()) or 1.0
    hhi = sum((v / tot) ** 2 for v in sector_w.values())
    maxdd = _max_dd(eq)
    metrics = [{
        "sharpe": _sharpe(rets),
        "sortino": _sortino(rets),
        "max_drawdown": maxdd,
        "calmar": _calmar(rets, maxdd),
        "win_loss": None if losses == 0 else wins / losses,
        "n_periods": len(curve),
        "sector_hhi": hhi,
        "method": "paper",
    }]
    def _pack(name: str, r: np.ndarray, equity_key: str) -> dict[str, Any]:
        e = np.array([c.get(equity_key) or 1.0 for c in curve], dtype=float)
        dd = _max_dd(e)
        return {
            "strategy": name,
            "sharpe": _sharpe(r),
            "max_drawdown": dd,
            "sortino": _sortino(r),
            "calmar": _calmar(r, dd),
            "terminal_equity": float(e[-1]) if len(e) else 1.0,
            "method": "strategy-compare",
        }
    comparison = [
        _pack("confidence-weighted", rets, "equity_cw"),
        _pack("equal-weight", rets_eq, "equity_equal"),
        _pack("sector-etf", rets_etf, "equity_etf"),
    ]
    return metrics, comparison
