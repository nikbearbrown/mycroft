import copy

from ecis.config.settings import settings
from ecis.db.init_db import get_connection, init_all, insert_default_weights
from ecis.db.ticker_registry import upsert_ticker
from ecis.governance.abtest import run_ab, stratify
from ecis.governance.consensus import benchmark_consensus
from ecis.governance.feature_store import get_vector, rollback, snapshot
from ecis.governance.freshness import FRESHNESS_THRESHOLD, composite, score_freshness


def _init(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_dir", tmp_path)
    monkeypatch.setattr(settings, "fmp_api_key", "")
    monkeypatch.setattr(settings, "normalised_dir", tmp_path / "normalised")
    settings.normalised_dir.mkdir(parents=True, exist_ok=True)
    init_all()
    insert_default_weights()


def _consensus_rows():
    return [
        {
            "ticker": "AAA", "quarter": "2022-Q1",
            "ecis_direction": "raised", "consensus_direction": "raised",
            "actual_direction": "raised", "ecis_confidence": 0.8, "consensus_confidence": 0.7,
        },
        {
            "ticker": "AAA", "quarter": "2022-Q2",
            "ecis_direction": "lowered", "consensus_direction": "raised",
            "actual_direction": "lowered", "ecis_confidence": 0.85, "consensus_confidence": 0.7,
        },
        {
            "ticker": "AAA", "quarter": "2022-Q3",
            "ecis_direction": "lowered", "consensus_direction": "lowered",
            "actual_direction": "lowered", "ecis_confidence": 0.75, "consensus_confidence": 0.8,
        },
        {
            "ticker": "BBB", "quarter": "2022-Q1",
            "ecis_direction": "maintained", "consensus_direction": "raised",
            "actual_direction": "maintained", "ecis_confidence": 0.7, "consensus_confidence": 0.6,
        },
        {
            "ticker": "BBB", "quarter": "2022-Q2",
            "ecis_direction": "raised", "consensus_direction": "maintained",
            "actual_direction": "raised", "ecis_confidence": 0.78, "consensus_confidence": 0.55,
        },
    ]


class TestConsensusBench:
    def test_head_to_head_and_lead(self):
        board, timing = benchmark_consensus(rows=_consensus_rows())
        by_src = {r["source"]: r for r in board}
        assert by_src["ecis"]["n"] == 5
        assert by_src["ecis"]["accuracy"] > by_src["consensus"]["accuracy"]
        assert by_src["ecis"]["winner"] == "ecis"
        assert any(r["ecis_lead"] == 1 for r in timing)
        q2 = next(r for r in timing if r["ticker"] == "AAA" and r["quarter"] == "2022-Q2")
        assert q2["ecis_lead"] == 1


class TestAB:
    def test_stratified_and_detects_lift(self):
        assigned = stratify(
            ["AAA", "BBB", "CCC", "DDD"],
            sectors={"AAA": "AI", "BBB": "AI", "CCC": "Software", "DDD": "Software"},
            seed=7,
        )
        by_sec = {}
        for row in assigned:
            by_sec.setdefault(row["sector"], []).append(row["arm"])
        for arms in by_sec.values():
            assert "treatment" in arms and "control" in arms

        rows = []
        for tkr, sector in (("AAA", "AI"), ("BBB", "AI"), ("CCC", "Software"), ("DDD", "Software")):
            for q in ("2022-Q1", "2022-Q2", "2022-Q3", "2022-Q4"):
                rows.append({
                    "ticker": tkr, "sector": sector, "quarter": q,
                    "y": 1, "control_hat": 0, "treatment_hat": 1,
                })
        _, results = run_ab(rows, seed=7, n_perm=200)
        hit = results[0]
        assert hit["effect"] > 0
        assert hit["p_value"] < 0.05
        assert hit["significant"] == 1
        assert hit["rollout"] == "promote"


class TestFreshness:
    def test_trigger_on_drift(self):
        assert composite(0.0, 0.0, 0.0, 0.0) > FRESHNESS_THRESHOLD
        scores, recs = score_freshness(signals={"psi": 0.4, "decay": 0.5, "embed": 0.4, "age_quarters": 8})
        assert scores
        assert all(s["recommend_retrain"] == 1 for s in scores)
        assert recs
        assert "concept-drift" in recs[0]["reasons"]
        ok, none = score_freshness(signals={"psi": 0.01, "decay": 0.0, "embed": 0.0, "age_quarters": 1})
        assert all(s["recommend_retrain"] == 0 for s in ok)
        assert none == []


class TestFeatureStore:
    def test_version_rollback_reproducible(self):
        base = [{
            "ticker": "AAA", "quarter": "2022-Q1",
            "vector": [0.1, 0.2, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.1],
        }]
        v1 = snapshot(rows=base, version="rev-v1", generated_at="2022-01-01T00:00:00Z")
        mutated = copy.deepcopy(base)
        mutated[0]["vector"] = [9.0] * 9
        v2 = snapshot(rows=mutated, version="rev-v2", generated_at="2022-04-01T00:00:00Z")
        stored = v1 + v2
        assert get_vector(v1, "AAA", "2022-Q1", "rev-v1") == [0.1, 0.2, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.1]
        restored, log = rollback(stored, "rev-v1")
        assert log[0]["to_version"] == "rev-v1"
        assert get_vector(restored, "AAA", "2022-Q1") == [0.1, 0.2, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.1]
        assert get_vector(restored, "AAA", "2022-Q1", "rev-v2") == [9.0] * 9


class TestPersist:
    def test_refresh_persists(self, tmp_path, monkeypatch):
        _init(tmp_path, monkeypatch)
        upsert_ticker("AAA", company_name="Alpha Analytics", sector="AI", market_cap=50_000_000_000)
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
        from ecis.governance.refresh import refresh_governance

        result = refresh_governance("AAA")
        assert result["tables"]["consensus_leaderboard"] >= 1
        assert result["tables"]["ab_results"] >= 1
        assert result["tables"]["model_freshness"] >= 1
        assert result["tables"]["feature_vectors"] >= 1
        assert fetch_table("consensus_leaderboard")
        assert fetch_table("ab_assignments")
        assert fetch_table("model_freshness")
        assert fetch_table("feature_vectors")
