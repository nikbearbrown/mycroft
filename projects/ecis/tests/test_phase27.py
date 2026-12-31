import copy

from ecis.config.settings import settings
from ecis.db.init_db import get_connection, init_all, insert_default_weights
from ecis.db.ticker_registry import upsert_ticker
from ecis.studio.annotations import add_annotation, false_positive_training_rows, persist_annotations
from ecis.studio.confusion import confusion_matrices
from ecis.studio.experiments import compare_experiments, log_experiment
from ecis.studio.project import project_embeddings
from ecis.studio.whatif import simulate


def _init(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_dir", tmp_path)
    monkeypatch.setattr(settings, "fmp_api_key", "")
    monkeypatch.setattr(settings, "normalised_dir", tmp_path / "normalised")
    settings.normalised_dir.mkdir(parents=True, exist_ok=True)
    init_all()
    insert_default_weights()


def _embed_rows():
    return [
        {"ticker": "AAA", "quarter": "2022-Q1", "sector": "AI", "direction": "raised",
         "vector": [1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0]},
        {"ticker": "AAA", "quarter": "2022-Q2", "sector": "AI", "direction": "raised",
         "vector": [1, 0.1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0]},
        {"ticker": "BBB", "quarter": "2022-Q1", "sector": "Software", "direction": "lowered",
         "vector": [0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0]},
        {"ticker": "BBB", "quarter": "2022-Q2", "sector": "Software", "direction": "lowered",
         "vector": [0, 0, 1.1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0]},
        {"ticker": "CCC", "quarter": "2022-Q1", "sector": "AI", "direction": "maintained",
         "vector": [0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0]},
        {"ticker": "CCC", "quarter": "2022-Q2", "sector": "AI", "direction": "maintained",
         "vector": [0, 0, 0, 0.9, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0]},
    ]


def _labelled():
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
            "ticker": "AAA", "quarter": q, "vector": list(v),
            "target": None if nxt is None else int(nxt != d),
            "current_direction": d, "next_direction": nxt,
        })
    return out


class TestProjections:
    def test_tsne_umap_two_d(self):
        pts = project_embeddings(rows=_embed_rows(), method="both", seed=7)
        assert {p["method"] for p in pts} == {"tsne", "umap"}
        assert all("x" in p and "y" in p for p in pts)
        again = project_embeddings(rows=_embed_rows(), method="tsne", seed=7)
        first = [(p["x"], p["y"]) for p in pts if p["method"] == "tsne"]
        second = [(p["x"], p["y"]) for p in again]
        assert first == second


class TestConfusionWhatIf:
    def test_confusion_and_simulator(self):
        cells = confusion_matrices(rows=_labelled())
        assert cells
        assert sum(c["n"] for c in cells) >= 1
        hist = [r for r in _labelled() if r["target"] is not None]
        base = simulate(hist[0]["vector"], rows=hist, models=("trees",))
        bumped = list(hist[0]["vector"])
        bumped[0] = 0.95
        nxt = simulate(bumped, rows=hist, models=("trees",))
        assert nxt["probability"] != base["probability"] or nxt["shap"]


class TestExperimentsAnnotations:
    def test_compare_and_fp_feed(self):
        a = log_experiment("a", metrics={"walkforward_accuracy": 0.5})
        b = log_experiment("b", metrics={"walkforward_accuracy": 0.7})
        cmp_ = compare_experiments(a, b)
        acc = next(r for r in cmp_ if r["metric"] == "walkforward_accuracy")
        assert abs((acc["delta"] or 0) - 0.2) < 1e-9
        note = add_annotation(target_type="signal", target_id="1", ticker="AAA",
                              tag="false positive", excerpt="maybe")
        fps = false_positive_training_rows([note])
        assert fps and fps[0]["source"] == "annotation"


class TestNavExport:
    def test_sections_and_pdf(self):
        from ecis.dashboard.shell import NAV, pdf_bytes
        assert set(NAV) == {"Predictions", "Signals", "Models", "Analytics", "Monitoring", "Settings"}
        blob = pdf_bytes("ECIS", ["gap", "ok"])
        assert blob.startswith(b"%PDF")


class TestPersist:
    def test_refresh_persists(self, tmp_path, monkeypatch):
        _init(tmp_path, monkeypatch)
        upsert_ticker("AAA", company_name="Alpha Analytics", sector="AI")
        conn = get_connection("signals")
        days = ("2022-01-15", "2022-04-15", "2022-07-15", "2022-10-15", "2023-01-15", "2023-04-15")
        dirs = ("raised", "raised", "lowered", "lowered", "raised", "maintained")
        for i, (day, direction) in enumerate(zip(days, dirs)):
            conn.execute(
                """INSERT INTO signals
                   (ticker, direction, confidence_raw, source_method, supporting_quote,
                    section_label, transcript_date, chunk_index, char_start, char_end,
                    hedging_index, fls_density, tone_shift)
                   VALUES ('AAA', ?, 0.8, 'triangulated', 'guidance outlook growth beat',
                           'prepared_remarks', ?, 0, 0, 40, ?, 0.3, 0.1)""",
                (direction, day, 0.1 * (i + 1)),
            )
        conn.commit()
        conn.close()
        from ecis.analytics.store import fetch_table
        from ecis.studio.refresh import refresh_studio

        persist_annotations([add_annotation(target_type="signal", target_id="1", ticker="AAA", tag="investigate")])
        result = refresh_studio("AAA")
        assert result["tables"]["embedding_projections"] >= 1
        assert result["tables"]["data_quality"] >= 1
        assert fetch_table("embedding_projections")
        assert fetch_table("data_quality")
        assert fetch_table("experiments")
        assert fetch_table("studio_annotations")
