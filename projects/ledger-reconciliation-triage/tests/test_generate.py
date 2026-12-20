"""Sprint 3 tests: seeded data, answer key, freeze lock, leakage guard."""

import json
from collections import Counter
from pathlib import Path

import pytest

from recon_triage import answer_key
from recon_triage.generate import CLASSES, CONTROL_ACCOUNT, generate, write

ROOT = Path(__file__).resolve().parents[1]


def test_same_seed_gives_identical_data():
    a, b = generate(seed=7), generate(seed=7)
    assert a.subledger == b.subledger and a.gl == b.gl and a.truth == b.truth


def test_different_seed_gives_different_data():
    assert generate(seed=7).truth != generate(seed=8).truth


def test_every_class_is_planted_per_class_times():
    ds = generate(seed=42, per_class=8)
    assert Counter(t["true_class"] for t in ds.truth) == {c: 8 for c in CLASSES}


def test_no_duplicate_ids_on_either_side():
    # Same-id duplicates must halt the run (Chapter 7), so the generator never makes them.
    ds = generate(seed=42)
    sl = [r["txn_id"] for r in ds.subledger]
    gl = [r["entry_id"] for r in ds.gl]
    assert len(sl) == len(set(sl)) and len(gl) == len(set(gl))


def test_every_answer_key_item_points_at_real_rows():
    ds = generate(seed=42)
    sl = {r["txn_id"] for r in ds.subledger}
    gl = {r["entry_id"] for r in ds.gl}
    for t in ds.truth:
        if t["subledger_txn_id"]:
            assert t["subledger_txn_id"] in sl
        if t["gl_entry_id"]:
            assert t["gl_entry_id"] in gl
    assert len({t["key"] for t in ds.truth}) == len(ds.truth)


def test_mapping_errors_sit_on_the_wrong_account():
    ds = generate(seed=42)
    gl = {r["entry_id"]: r for r in ds.gl}
    for t in ds.truth:
        if t["true_class"] == "mapping_error":
            assert gl[t["gl_entry_id"]]["account"] != CONTROL_ACCOUNT


def test_gl_duplicate_always_gets_the_later_entry_id():
    ds = generate(seed=42)
    by_txn = {}
    for r in ds.gl:
        if r["txn_id"]:
            by_txn.setdefault(r["txn_id"], []).append(r["entry_id"])
    for t in ds.truth:
        if t["true_class"] == "duplicate" and t["side"] == "gl_only":
            gl_row = next(r for r in ds.gl if r["entry_id"] == t["gl_entry_id"])
            assert t["gl_entry_id"] == max(by_txn[gl_row["txn_id"]])


def test_noise_zero_plants_no_misleading_cues():
    assert not any(t["noisy_cue"] for t in generate(seed=42, noise=0.0).truth)


def test_write_produces_files_whose_totals_match_the_manifest(tmp_path):
    ds = generate(seed=42)
    write(ds, tmp_path / "dev", tmp_path / "key.json", 42, {"noise": 0.15})
    manifest = json.loads((tmp_path / "dev" / "manifest.json").read_text())
    assert manifest["subledger"]["row_count"] == len(ds.subledger)
    assert manifest["gl"]["row_count"] == len(ds.gl)
    key = json.loads((tmp_path / "key.json").read_text())
    assert sum(key["counts"].values()) == len(key["items"]) == 40


def test_freeze_then_verify_detects_any_change(tmp_path):
    key = tmp_path / "answer-key-dev.json"
    key.write_text('{"items": []}')
    lock = tmp_path / "lock.json"
    answer_key.freeze([key], lock, "Amruta Naik")
    # the lock stores paths as given; verify relative to "/" for an absolute path
    assert answer_key.verify(lock, Path("/")) == []
    key.write_text('{"items": [1]}')
    assert answer_key.verify(lock, Path("/")) == [f"changed since freeze: {key.as_posix()}"]


def test_freeze_requires_a_named_person(tmp_path):
    key = tmp_path / "k.json"
    key.write_text("{}")
    with pytest.raises(ValueError):
        answer_key.freeze([key], tmp_path / "lock.json", "   ")


ALLOWED_TO_READ_KEY = {"freeze-answer-key.py", "answer_key.py", "generate.py",
                       "generate-seeded-data.py"}


def test_no_step_script_or_model_reads_the_answer_key():
    """Leakage guard: only the generator and the freeze/verify code may touch the key."""
    offenders = []
    for path in (ROOT / "scripts").rglob("*.py"):
        if path.name in ALLOWED_TO_READ_KEY:
            continue
        text = path.read_text(encoding="utf-8")
        if "answer-key" in text or "answer_key" in text or "answer-keys" in text:
            offenders.append(path.relative_to(ROOT).as_posix())
    assert offenders == [], f"these files reference the answer key: {offenders}"
