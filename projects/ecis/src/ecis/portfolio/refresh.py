"""Persist multi-task, PPO, LLM bench, and paper-trading snapshots."""

from __future__ import annotations

from typing import Any

from ecis.analytics.store import replace_rows
from ecis.portfolio.compare import compare_multitask
from ecis.portfolio.encoder import score_multitask
from ecis.portfolio.llm_bench import compare_llms
from ecis.portfolio.paper import paper_trade
from ecis.portfolio.ppo import policies_from_rows
from ecis.portfolio.risk import summarize_risk
from ecis.portfolio.sizing import size_positions


def refresh_portfolio(ticker: str | None = None) -> dict[str, Any]:
    mt = score_multitask(ticker)
    comparison = compare_multitask(ticker)
    policies = policies_from_rows(ticker=ticker)
    llms = compare_llms(ticker)
    positions = size_positions(mt, ticker=ticker)
    curve = paper_trade(positions, ticker=ticker)
    risk, strategies = summarize_risk(curve, positions, ticker=ticker)

    counts = {
        "multitask_predictions": replace_rows(
            "multitask_predictions",
            mt,
            ("ticker", "quarter", "direction_prob", "direction_hat", "direction_actual",
             "magnitude", "magnitude_actual", "timing", "timing_actual", "method"),
        ),
        "multitask_comparison": replace_rows(
            "multitask_comparison",
            comparison,
            ("task", "metric", "multitask", "single_task", "delta", "winner", "n", "method"),
        ),
        "rl_policies": replace_rows(
            "rl_policies",
            policies,
            ("context", "weights", "reader", "model", "speaker", "quality", "section", "reward", "n", "method"),
        ),
        "llm_benchmarks": replace_rows(
            "llm_benchmarks",
            llms,
            ("llm_model", "ollama_tag", "n_samples", "brier", "skill_score", "ece",
             "murphy_uncertainty", "skipped", "temperature", "top_p", "max_tokens", "note", "method"),
        ),
        "portfolio_positions": replace_rows(
            "portfolio_positions",
            positions,
            ("ticker", "quarter", "sector", "confidence", "uncertainty", "equal_weight",
             "raw_size", "size", "capped", "direction_hat", "direction_actual", "method"),
        ),
        "portfolio_equity": replace_rows(
            "portfolio_equity",
            curve,
            ("quarter", "ret_cw", "ret_equal", "ret_etf", "equity_cw", "equity_equal",
             "equity_etf", "drawdown", "n_positions", "method"),
        ),
        "portfolio_risk": replace_rows(
            "portfolio_risk",
            risk,
            ("sharpe", "sortino", "max_drawdown", "calmar", "win_loss", "n_periods", "sector_hhi", "method"),
        ),
        "strategy_comparison": replace_rows(
            "strategy_comparison",
            strategies,
            ("strategy", "sharpe", "max_drawdown", "sortino", "calmar", "terminal_equity", "method"),
        ),
    }
    return {"ticker": ticker, "tables": counts}
