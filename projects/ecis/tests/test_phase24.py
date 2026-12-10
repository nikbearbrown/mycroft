import json

import numpy as np

from ecis.config.settings import settings
from ecis.db.init_db import get_connection, init_all, insert_default_weights
from ecis.db.ticker_registry import upsert_ticker
from ecis.portfolio.encoder import attach_targets, fit_multitask, predict_multitask
from ecis.portfolio.llm_bench import BENCH_ALIASES, compare_llms
from ecis.portfolio.paper import paper_trade
from ecis.portfolio.ppo import DIMS, fit_ppo, policies_from_rows
from ecis.portfolio.risk import summarize_risk
from ecis.portfolio.sizing import MAX_NAME, size_positions


def _init(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_dir", tmp_path)
    monkeypatch.setattr(settings, "fmp_api_key", "")
    monkeypatch.setattr(settings, "normalised_dir", tmp_path / "normalised")
    settings.normalised_dir.mkdir(parents=True, exist_ok=True)
    init_all()
    insert_default_weights()


def _rows():
    vecs = [
        [0.1, 50, 0, 0, 0.1, 0, 0, 0, 0.2],
        [0.2, 48, 0, 0, 0.2, 0, 0, 0, 0.1],
        [0.8, 30, 0, 0, 0.7, 0, 0, 0, -0.4],
        [0.9, 28, 0, 0, 0.8, 0, 0, 0, -0.5],
        [0.3, 45, 0, 0, 0.2, 0, 0, 0, 0.0],
        [0.25, 46, 0, 0, 0.2, 0, 0, 0, 0.1],
    ]
    dirs = ("raised", "raised", "lowered", "lowered", "maintained", "maintained")
    qs = ("2022-Q1", "2022-Q2", "2022-Q3", "2022-Q4", "2023-Q1", "2023-Q2")
    out = []
    for i, (v, d, q) in enumerate(zip(vecs, dirs, qs)):
        nxt = dirs[i + 1] if i + 1 < len(dirs) else None
        out.append({
            "ticker": "AAA",
            "quarter": q,
            "vector": v,
            "target": None if nxt is None else int(nxt != d),
            "current_direction": d,
            "next_direction": nxt,
        })
    return out


class TestMultitaskAndRl:
    def test_shared_encoder_three_heads(self):
        rows = attach_targets(_rows())
        X = np.array([r["vector"] for r in rows], dtype=float)
        y_dir = np.array([0.0 if r.get("y_direction") is None else float(r["y_direction"]) for r in rows])
        y_mag = np.array([0.0 if r.get("y_magnitude") is None else float(r["y_magnitude"]) for r in rows])
        y_time = np.array([4.0 if r.get("y_timing") is None else float(r["y_timing"]) for r in rows])
        mask = {
            "dir": np.array([r.get("y_direction") is not None for r in rows]),
            "mag": np.array([r.get("y_magnitude") is not None for r in rows]),
            "time": np.array([r.get("y_timing") is not None for r in rows]),
        }
        model = fit_multitask(X, y_dir, y_mag, y_time, mask)
        preds = predict_multitask(X, model)
        assert len(preds) == len(rows)
        assert all(0.0 <= p["direction_prob"] <= 1.0 for p in preds)
        assert all("magnitude" in p and "timing" in p for p in preds)

    def test_ppo_weights_sum_to_one(self):
        w = fit_ppo(_rows())
        state = np.array([-0.5, 0.7, 0.6, 0.8])
        z = w @ state
        z = z - z.max()
        e = np.exp(np.clip(z, -20, 20))
        a = e / e.sum()
        assert abs(float(a.sum()) - 1.0) < 1e-6
        assert len(DIMS) == 5
        pols = policies_from_rows(_rows())
        assert pols
        for p in pols:
            weights = json.loads(p["weights"])
            assert abs(sum(weights.values()) - 1.0) < 1e-3

    def test_llm_aliases_without_ollama(self):
        assert settings.model_alias("phi3:mini") == "phi"
        assert settings.model_alias("gemma2:9b") == "gemma"
        assert settings.model_alias("mixtral:8x7b") == "mixtral"
        assert set(BENCH_ALIASES) == {"llama", "mistral", "qwen", "phi", "gemma", "mixtral"}
        rows = compare_llms()
        assert {r["llm_model"] for r in rows} == set(BENCH_ALIASES)
        assert all(r["skipped"] in (0, 1) for r in rows)


class TestPaperTrading:
    def test_sizing_and_walk_forward(self):
        preds = [
            {"ticker": "AAA", "quarter": "2022-Q1", "direction_prob": 0.9, "direction_hat": 1, "direction_actual": 1},
            {"ticker": "AAA", "quarter": "2022-Q2", "direction_prob": 0.2, "direction_hat": 0, "direction_actual": 0},
        ]
        pos = size_positions(preds)
        hi = next(p for p in pos if p["quarter"] == "2022-Q1")
        lo = next(p for p in pos if p["quarter"] == "2022-Q2")
        assert abs(hi["size"]) <= MAX_NAME + 1e-9
        assert abs(hi["size"]) > abs(lo["size"])
        curve = paper_trade(pos)
        assert [c["quarter"] for c in curve] == sorted(c["quarter"] for c in curve)
        assert curve[0]["equity_cw"] != 1.0 or curve[0]["ret_cw"] == 0.0
        later = curve[-1]["equity_cw"]
        earlier = curve[0]["equity_cw"]
        assert later == earlier * (1 + curve[-1]["ret_cw"])
        metrics, strategies = summarize_risk(curve, pos)
        assert metrics[0]["max_drawdown"] <= 0
        assert {s["strategy"] for s in strategies} == {"confidence-weighted", "equal-weight", "sector-etf"}

    def test_refresh_persists(self, tmp_path, monkeypatch):
        _init(tmp_path, monkeypatch)
        upsert_ticker("AAA", company_name="Alpha Analytics", sector="AI")
        conn = get_connection("signals")
        days = (
            "2022-01-15", "2022-04-15", "2022-07-15",
            "2022-10-15", "2023-01-15", "2023-04-15",
        )
        dirs = ("raised", "raised", "lowered", "lowered", "raised", "maintained")
        for i, (day, direction) in enumerate(zip(days, dirs)):
            conn.execute(
                """INSERT INTO signals
                   (ticker, direction, confidence_raw, source_method, supporting_quote,
                    section_label, transcript_date, chunk_index, char_start, char_end,
                    hedging_index, fls_density, tone_shift)
                   VALUES ('AAA', ?, 0.8, 'triangulated', 'guidance outlook',
                           'prepared_remarks', ?, 0, 0, 40, ?, 0.3, 0.1)""",
                (direction, day, 0.1 * (i + 1)),
            )
        conn.commit()
        conn.close()
        from ecis.analytics.store import fetch_table
        from ecis.portfolio.refresh import refresh_portfolio

        result = refresh_portfolio("AAA")
        assert result["tables"]["multitask_predictions"] >= 1
        assert result["tables"]["llm_benchmarks"] == 6
        assert fetch_table("multitask_predictions")
        assert fetch_table("rl_policies")
        assert fetch_table("portfolio_equity")
        assert fetch_table("strategy_comparison")
