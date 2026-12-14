import json

import numpy as np

from ecis.attention.bnn import fit_bnn, predict_bnn
from ecis.attention.contrastive import change_magnitude, pair_quarters
from ecis.attention.ensemble import compare_uncertainty
from ecis.attention.gp import fit_gp, predict_gp
from ecis.attention.notify import deliver
from ecis.attention.rules import default_rules, evaluate_rules, suppress_events
from ecis.attention.weighting import attention_weights, context_bias
from ecis.db.init_db import get_connection, init_all, insert_default_weights
from ecis.db.ticker_registry import upsert_ticker
from ecis.guidance_models.revision_features import FEATURE_NAMES


def _init(tmp_path, monkeypatch):
    from ecis.config.settings import settings

    monkeypatch.setattr(settings, "db_dir", tmp_path)
    monkeypatch.setattr(settings, "fmp_api_key", "")
    monkeypatch.setattr(settings, "normalised_dir", tmp_path / "normalised")
    settings.normalised_dir.mkdir(parents=True, exist_ok=True)
    init_all()
    insert_default_weights()


class TestAttentionAndUncertainty:
    def test_attention_weights_sum_to_one(self):
        x = np.array([0.8, 40.0, 0.1, 0.0, 0.6, 0.0, 0.2, -0.1, -0.5])
        w = np.ones(len(FEATURE_NAMES))
        a = attention_weights(x, w, contradiction=0.8)
        assert abs(float(a.sum()) - 1.0) < 1e-6
        assert a[0] > a[7]
        bias = context_bias(x, 0.8)
        assert bias[0] > 0 and bias[4] > 0

    def test_contrastive_shift_larger(self):
        stable = [0.1] * 9
        shifted = [0.9] * 9
        assert change_magnitude(stable, shifted) > change_magnitude(stable, [0.12] * 9)
        pairs = pair_quarters([
            {"ticker": "AAA", "quarter": "2023-Q1", "vector": stable, "target": 0, "current_direction": "maintained"},
            {"ticker": "AAA", "quarter": "2023-Q2", "vector": stable, "target": 0, "current_direction": "maintained"},
            {"ticker": "AAA", "quarter": "2023-Q3", "vector": shifted, "target": 1, "current_direction": "lowered"},
        ])
        assert len(pairs) == 2
        assert pairs[-1]["magnitude"] > pairs[0]["magnitude"]
        assert pairs[-1]["revised"] == 1

    def test_bnn_interval_covers_mean(self):
        rng = np.random.default_rng(1)
        X = rng.normal(0, 0.3, (24, 9))
        y = (X[:, 0] > 0).astype(float)
        mu, sigma = fit_bnn(X, y, rng=rng)
        preds = predict_bnn(X[:4], mu, sigma, rng=rng)
        assert preds
        for row in preds:
            assert row["lower"] <= row["probability"] <= row["upper"]

    def test_gp_far_is_wider(self):
        X = np.zeros((6, 9))
        X[:, 0] = np.linspace(0, 0.2, 6)
        y = np.array([0, 0, 0, 1, 1, 1], dtype=float)
        model = fit_gp(X, y)
        near = predict_gp(model, X[1:2])[0]
        far = predict_gp(model, np.ones((1, 9)) * 4)[0]
        assert far["width"] > near["width"]
        assert far["variance"] > near["variance"]

    def test_meta_abstain_when_methods_agree(self):
        bnn = [{"ticker": "AAA", "quarter": "2023-Q1", "width": 0.5, "lower": 0.1, "upper": 0.6, "actual": 1}]
        gp = [{"ticker": "AAA", "quarter": "2023-Q1", "width": 0.4, "lower": 0.2, "upper": 0.6, "actual": 1}]
        rows = compare_uncertainty(bnn=bnn, gp=gp)
        hit = next(r for r in rows if r["ticker"] == "AAA")
        assert hit["n_high"] >= 2
        assert hit["meta_abstain"] == 1


class TestAlerts:
    def test_rule_and_suppression_and_notify(self):
        rules = default_rules()
        events = evaluate_rules(rules, extra={
            "contradictions": [{"ticker": "AAA", "quarter": "2023-Q1", "severity": 0.9}],
            "ood": [],
            "spillover": [],
            "drift": [],
            "topic_shift": [],
            "abstention": [],
        })
        assert any(e["alert_type"] == "contradiction" and e["ticker"] == "AAA" for e in events)
        first = suppress_events(events, existing=[])
        assert all(e["suppressed"] == 0 for e in first)
        again = suppress_events(events, existing=first)
        assert all(e["suppressed"] == 1 for e in again)
        escalated = suppress_events(
            [{**events[0], "severity": "critical"}],
            existing=first,
        )
        assert escalated[0]["escalated"] == 1
        assert escalated[0]["suppressed"] == 0
        notes = deliver(first)
        assert any(n["channel"] == "dashboard" and n["status"] == "delivered" for n in notes)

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
                   VALUES ('AAA', ?, 0.8, 'triangulated', 'guidance outlook hedge',
                           'prepared_remarks', ?, 0, 0, 40, ?, 0.3, 0.1)""",
                (direction, day, 0.15 * (i + 1)),
            )
        conn.commit()
        conn.close()
        agents = get_connection("agents")
        agents.execute(
            """INSERT INTO contradictions
               (ticker, transcript_date, quarter, rule, severity, resolution, tone, hedging, confidence, dodge, tier)
               VALUES ('AAA', '2023-04-15', '2023-Q2', 'tone_hedge', 0.85, 'unresolved', 0.1, 0.8, 0.5, 0.4, 'high')"""
        )
        agents.commit()
        agents.close()
        from ecis.analytics.store import fetch_table
        from ecis.attention.refresh import refresh_attention

        result = refresh_attention("AAA")
        assert result["tables"]["attention_weights"] >= 1
        assert result["tables"]["alert_rules"] >= 1
        rows = fetch_table("attention_weights")
        assert rows
        weights = json.loads(rows[0]["weights"])
        assert abs(sum(weights.values()) - 1.0) < 1e-3
        assert fetch_table("contrastive_changes")
        assert fetch_table("alert_events")
        assert fetch_table("alert_notifications")
