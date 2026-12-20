import copy

from ecis.config.settings import settings
from ecis.db.init_db import get_connection, init_all, insert_default_weights
from ecis.db.ticker_registry import upsert_ticker
from ecis.validation.caps import cap_audit, cap_tier
from ecis.validation.impact import COMPONENTS, component_impact
from ecis.validation.models import MODELS
from ecis.validation.sectors import sector_breakdown
from ecis.validation.walkforward import folds, walk_forward


def _init(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_dir", tmp_path)
    monkeypatch.setattr(settings, "fmp_api_key", "")
    monkeypatch.setattr(settings, "normalised_dir", tmp_path / "normalised")
    settings.normalised_dir.mkdir(parents=True, exist_ok=True)
    init_all()
    insert_default_weights()


def _labelled(ticker="AAA", sector="AI", market_cap=50_000_000_000):
    vecs = [
        [0.1, 50, 0, 0, 0.1, 0, 0, 0, 0.2],
        [0.2, 48, 0, 0, 0.2, 0, 0, 0, 0.1],
        [0.8, 30, 0, 0, 0.7, 0, 0, 0, -0.4],
        [0.9, 28, 0, 0, 0.8, 0, 0, 0, -0.5],
        [0.3, 45, 0, 0, 0.2, 0, 0, 0, 0.0],
        [0.25, 46, 0, 0, 0.2, 0, 0, 0, 0.1],
        [0.85, 32, 0, 0, 0.75, 0, 0, 0, -0.3],
        [0.15, 49, 0, 0, 0.15, 0, 0, 0, 0.15],
    ]
    dirs = ("raised", "raised", "lowered", "lowered", "maintained", "maintained", "lowered", "raised")
    qs = ("2022-Q1", "2022-Q2", "2022-Q3", "2022-Q4", "2023-Q1", "2023-Q2", "2023-Q3", "2023-Q4")
    out = []
    for i, (v, d, q) in enumerate(zip(vecs, dirs, qs)):
        nxt = dirs[i + 1] if i + 1 < len(dirs) else None
        out.append({
            "ticker": ticker,
            "quarter": q,
            "vector": list(v),
            "target": None if nxt is None else int(nxt != d),
            "current_direction": d,
            "next_direction": nxt,
            "sector": sector,
            "market_cap": market_cap,
            "cap_tier": cap_tier(market_cap),
        })
    return out


class TestWalkForward:
    def test_no_lookahead_and_families(self):
        rows = _labelled()
        labelled = [r for r in rows if r["target"] is not None]
        for q, train, test in folds(labelled):
            assert train
            assert all(r["quarter"] < q for r in train)
            assert all(r["quarter"] == q for r in test)
            assert max(r["quarter"] for r in train) < q

        scores, curves = walk_forward(rows=rows)
        assert {s["model"] for s in scores} == set(MODELS)
        assert all(s["max_train_quarter"] < s["quarter"] for s in scores)
        assert {c["model"] for c in curves} == set(MODELS)

        mutated = copy.deepcopy(rows)
        last = max(r["quarter"] for r in labelled)
        for row in mutated:
            if row["quarter"] == last:
                row["vector"] = [999.0] * 9
        scores2, _ = walk_forward(rows=mutated)
        earlier = {(s["model"], s["quarter"]): s["brier"] for s in scores if s["quarter"] < last}
        earlier2 = {(s["model"], s["quarter"]): s["brier"] for s in scores2 if s["quarter"] < last}
        assert earlier == earlier2

    def test_seed_stable(self):
        rows = _labelled()
        a, _ = walk_forward(rows=rows)
        b, _ = walk_forward(rows=rows)
        assert [(s["model"], s["quarter"], s["brier"]) for s in a] == [
            (s["model"], s["quarter"], s["brier"]) for s in b
        ]


class TestImpactSectorCap:
    def test_ablation_ranks(self):
        impact = component_impact(rows=_labelled())
        names = {r["component"] for r in impact}
        assert names == set(COMPONENTS)
        ranks = [r["rank"] for r in impact]
        assert sorted(ranks) == list(range(1, len(COMPONENTS) + 1))
        assert all(r["delta"] is None or isinstance(r["delta"], float) for r in impact)

    def test_sector_and_cap_tiers(self):
        large = _labelled("AAA", sector="AI", market_cap=80_000_000_000)
        small = _labelled("BBB", sector="Software", market_cap=500_000_000)
        rows = large + small
        sectors = sector_breakdown(rows=rows)
        assert {r["sector"] for r in sectors} >= {"AI", "Software"}
        assert all("brier" in r and "ece" in r and "information_ratio" in r for r in sectors)
        assert all(r["flag"] in ("ok", "overestimate") for r in sectors)
        caps = cap_audit(rows=rows)
        assert {r["tier"] for r in caps} >= {"large", "small"}
        assert all("accuracy" in r and "mean_confidence" in r for r in caps)


class TestPersist:
    def test_refresh_persists(self, tmp_path, monkeypatch):
        _init(tmp_path, monkeypatch)
        upsert_ticker("AAA", company_name="Alpha Analytics", sector="AI", market_cap=50_000_000_000)
        conn = get_connection("signals")
        days = (
            "2022-01-15", "2022-04-15", "2022-07-15",
            "2022-10-15", "2023-01-15", "2023-04-15",
            "2023-07-15", "2023-10-15",
        )
        dirs = ("raised", "raised", "lowered", "lowered", "raised", "maintained", "lowered", "raised")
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
        from ecis.validation.refresh import refresh_validation

        result = refresh_validation("AAA")
        assert result["tables"]["walkforward_scores"] >= 1
        assert result["tables"]["component_impact"] == len(COMPONENTS)
        assert fetch_table("walkforward_scores")
        assert fetch_table("walkforward_curves")
        assert fetch_table("component_impact")
        assert fetch_table("sector_accuracy")
        assert fetch_table("cap_equity")
