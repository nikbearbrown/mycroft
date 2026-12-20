"""Sprint 4 break tests for steps 1-3.

Each test plants one Chapter 7 failure mode in a copy of the seeded data and
checks that the recipe halts with a finding that names it.
"""

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from recon_triage.generate import generate, write
from recon_triage.steps import Halt, ingest, load_manifest, validate_shape, verify_provenance

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def data(tmp_path):
    d = tmp_path / "dev"
    write(generate(seed=42), d, tmp_path / "key.json", 42, {})
    return d


def edit_manifest(d, fn):
    m = json.loads((d / "manifest.json").read_text())
    fn(m)
    (d / "manifest.json").write_text(json.dumps(m))


def edit_rows(d, name, fn):
    with open(d / name, newline="") as f:
        rows = list(csv.DictReader(f))
    rows = fn(rows)
    header = list(rows[0].keys())
    with open(d / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)


def run_all(d):
    verify_provenance(d)
    return validate_shape(ingest(d), load_manifest(d))


def halt_findings(d):
    with pytest.raises(Halt) as e:
        run_all(d)
    return " | ".join(e.value.findings)


# --- the happy path --------------------------------------------------------


def test_clean_data_passes_and_both_control_totals_tie(data):
    out = run_all(data)
    assert out["control_totals"]["subledger"]["difference"] == "0.00"
    assert out["control_totals"]["gl"]["difference"] == "0.00"
    assert len(out["subledger"]) == 336 and len(out["gl"]) == 328


# --- step 1: provenance ----------------------------------------------------


def test_period_mismatch_between_extracts_halts(data):
    edit_manifest(data, lambda m: m["gl"].update(period="2026-09"))
    assert "period differs" in halt_findings(data)


def test_entity_mismatch_halts(data):
    edit_manifest(data, lambda m: m["subledger"].update(entity="ACME-UK"))
    assert "entity differs" in halt_findings(data)


def test_missing_file_halts(data):
    (data / "gl.csv").unlink()
    assert "gl file missing" in halt_findings(data)


def test_live_mode_without_approval_halts(data):
    edit_manifest(data, lambda m: m.update(mode="live"))
    assert "approval record" in halt_findings(data)


# --- step 2: ingest --------------------------------------------------------


def test_missing_column_halts_at_ingest(data):
    edit_rows(data, "subledger.csv", lambda rows: [{k: v for k, v in r.items() if k != "currency"} for r in rows])
    with pytest.raises(Halt) as e:
        ingest(data)
    assert "missing ['currency']" in e.value.findings[0]


# --- step 3: shape, duplicates, control totals ------------------------------


def test_same_id_duplicate_halts(data):
    def dup(rows):
        return rows + [dict(rows[0])]
    edit_rows(data, "subledger.csv", dup)
    findings = halt_findings(data)
    assert "txn_id" in findings and "unique" in findings


def test_truncated_export_halts_on_row_count_and_control_total(data):
    edit_rows(data, "gl.csv", lambda rows: rows[:-1])
    findings = halt_findings(data)
    assert "row count 327 != system reported 328" in findings
    assert "gl control total" in findings


def test_three_decimal_amount_halts(data):
    def bad(rows):
        rows[3]["amount"] = "100.005"
        return rows
    edit_rows(data, "subledger.csv", bad)
    assert "decimal places" in halt_findings(data).lower()


def test_posting_date_outside_period_halts(data):
    def bad(rows):
        rows[5]["posting_date"] = "2026-11-02"
        return rows
    edit_rows(data, "gl.csv", bad)
    assert "posting_date" in halt_findings(data)


def test_every_finding_is_reported_not_just_the_first(data):
    def bad(rows):
        rows[1]["amount"] = "1.001"
        rows[2]["currency"] = "EUR"
        return rows
    edit_rows(data, "subledger.csv", bad)
    with pytest.raises(Halt) as e:
        run_all(data)
    assert len(e.value.findings) >= 3  # bad amount, bad currency, control total


# --- the scripts themselves --------------------------------------------------


def test_step_script_exits_2_and_writes_a_halt_log(data, tmp_path):
    edit_manifest(data, lambda m: m["gl"].update(period="2026-09"))
    script = ROOT / "scripts/tools/subledger-to-gl-reconciliation-triage-verify-provenance.py"
    proc = subprocess.run([sys.executable, str(script), "--sample", "--input", str(data)],
                          cwd=tmp_path, capture_output=True, text=True)
    assert proc.returncode == 2
    assert "HALT-AWAITING-HUMAN" in proc.stdout
    log = json.loads((tmp_path / "logs/subledger-to-gl-reconciliation-triage-verify-provenance-HALT.json").read_text())
    assert log["status"] == "HALT-AWAITING-HUMAN"
