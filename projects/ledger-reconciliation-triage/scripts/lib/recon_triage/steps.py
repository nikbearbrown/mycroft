"""Steps 1-3 of the recipe (Sprint 4): verify provenance, ingest, validate shape.

Each step either returns its output or raises Halt with every finding it saw.
A halt is the recipe working, not failing: Chapter 7 says the recipe must stop
on bad sources, period mismatches, broken control totals and duplicate ids,
and wait for a human.
"""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd
import pandera.pandas as pa
from pydantic import ValidationError

from .schema import SCHEMA_VERSION, GLRow, SubledgerRow

SIDES = {"subledger": (SubledgerRow, "txn_id"), "gl": (GLRow, "entry_id")}
OPTIONAL_FIELDS = {"invoice_id", "journal_ref", "txn_id"}


class Halt(Exception):
    def __init__(self, step: str, findings: list[str]):
        self.step, self.findings = step, findings
        super().__init__(f"{step} halted: " + "; ".join(findings))


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str) + "\n", encoding="utf-8")
    return path


def load_manifest(input_dir: Path) -> dict:
    p = input_dir / "manifest.json"
    if not p.exists():
        raise Halt("verify-provenance", [f"no manifest.json in {input_dir}"])
    return json.loads(p.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- step 1


def verify_provenance(input_dir: Path) -> dict:
    """Both extracts exist, are fingerprinted, and declare the same entity and period."""
    m = load_manifest(input_dir)
    findings = []
    for key in ("entity", "control_account", "period", "as_of", "mode"):
        if not m.get(key):
            findings.append(f"manifest missing '{key}'")
    sources = {}
    for side in SIDES:
        block = m.get(side) or {}
        f = input_dir / block.get("file", f"{side}.csv")
        if not f.exists():
            findings.append(f"{side} file missing: {f.name}")
            continue
        sources[side] = {"file": f.name, "sha256": sha256(f),
                         "source_system": block.get("source_system"),
                         "entity": block.get("entity"), "period": block.get("period")}
    if len(sources) == 2:
        sl, gl = sources["subledger"], sources["gl"]
        if sl["entity"] != gl["entity"]:
            findings.append(f"entity differs: subledger {sl['entity']} vs GL {gl['entity']}")
        if sl["period"] != gl["period"]:
            findings.append(f"period differs: subledger {sl['period']} vs GL {gl['period']}")
        if m.get("period") and sl["period"] != m["period"]:
            findings.append(f"extracts cover {sl['period']} but the run is for {m['period']}")
    if m.get("mode") not in (None, "sample"):
        findings.append(f"mode '{m.get('mode')}' needs an approval record (gate 2); only 'sample' is allowed")
    if findings:
        raise Halt("verify-provenance", findings)
    return {"step": "verify-provenance", "entity": m["entity"], "account": m["control_account"],
            "period": m["period"], "as_of": m["as_of"], "mode": m["mode"], "sources": sources,
            "checked_at": now()}


# ---------------------------------------------------------------- step 2


def ingest(input_dir: Path) -> dict:
    """Read both CSVs read-only and carry every row verbatim (all values stay text)."""
    m = load_manifest(input_dir)
    envelopes = {}
    for side, (model, _) in SIDES.items():
        f = input_dir / m[side]["file"]
        expected = list(model.model_fields)
        with open(f, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            header = reader.fieldnames or []
            if header != expected:
                missing = [c for c in expected if c not in header]
                extra = [c for c in header if c not in expected]
                raise Halt("ingest-inputs", [f"{side} header mismatch: missing {missing}, unexpected {extra}"])
            records = [dict(row) for row in reader]
        envelopes[side] = {"source_name": side, "file": f.name, "sha256": sha256(f),
                           "fetched_at": now(), "sample_mode": m.get("mode") == "sample",
                           "row_count": len(records), "records": records}
    return {"step": "ingest-inputs", "period": m["period"], **envelopes}


# ---------------------------------------------------------------- step 3


def _row_schema(id_col: str, period: str) -> pa.DataFrameSchema:
    y, mth = map(int, period.split("-"))
    start = pd.Timestamp(date(y, mth, 1))
    end = start + pd.offsets.MonthEnd(0)
    return pa.DataFrameSchema(
        {
            id_col: pa.Column(str, unique=True, report_duplicates="all"),
            "period": pa.Column(str, pa.Check.eq(period)),
            "posting_date": pa.Column("datetime64[ns]", pa.Check.in_range(start, end)),
            "currency": pa.Column(str, pa.Check.eq("USD")),
        },
        strict=False,
    )


def validate_shape(raw: dict, manifest: dict) -> dict:
    """Validate every row (pydantic), check the files as a whole (pandera), tie control totals."""
    period = manifest["period"]
    findings: list[str] = []
    verified: dict = {}
    totals: dict = {}

    for side, (model, id_col) in SIDES.items():
        rows = raw[side]["records"]
        good = []
        for i, row in enumerate(rows, start=2):  # line 1 is the header
            clean = {k: (None if (v == "" and k in OPTIONAL_FIELDS) else v) for k, v in row.items()}
            try:
                good.append(model(**clean))
            except ValidationError as e:
                errs = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())
                findings.append(f"{side} line {i} ({row.get(id_col, '?')}): {errs}")

        # File-level checks, run on the raw text so every row is seen even if a few failed above.
        df = pd.DataFrame(rows)
        if not df.empty:
            df["posting_date"] = pd.to_datetime(df["posting_date"], errors="coerce")
            try:
                _row_schema(id_col, period).validate(df, lazy=True)
            except pa.errors.SchemaErrors as e:
                for _, fc in e.failure_cases.iterrows():
                    findings.append(f"{side} {fc['column']}: {fc['check']} failed for value {fc['failure_case']!r}")

        # Control totals: the export must agree with what its source system reported.
        try:
            export_total = sum((Decimal(r["amount"]) for r in rows), Decimal("0.00"))
        except InvalidOperation:
            export_total = None
        block = manifest[side]
        reported = Decimal(block["system_reported_total"])
        totals[side] = {"rows_in_export": len(rows), "rows_reported": block["row_count"],
                        "export_total": str(export_total), "system_reported_total": str(reported),
                        "difference": str(export_total - reported) if export_total is not None else None}
        if len(rows) != block["row_count"]:
            findings.append(f"{side} row count {len(rows)} != system reported {block['row_count']} (truncated export?)")
        if export_total is None:
            findings.append(f"{side} control total could not be computed (non-numeric amount)")
        elif export_total != reported:
            findings.append(f"{side} control total {export_total} != system reported {reported}")
        verified[side] = [r.model_dump(mode="json") for r in good]

    control = manifest["control_account"]
    totals["gl_control_account_total"] = str(sum(
        (Decimal(r["amount"]) for r in verified.get("gl", []) if r["account"] == control), Decimal("0.00")))
    totals["subledger_minus_gl_control"] = str(
        Decimal(totals["subledger"]["export_total"]) - Decimal(totals["gl_control_account_total"])
    ) if totals["subledger"]["export_total"] != "None" else None

    if findings:
        raise Halt("validate-data-shape", findings)
    return {"step": "validate-data-shape", "schema_version": SCHEMA_VERSION, "period": period,
            "entity": manifest["entity"], "control_account": control, "control_totals": totals,
            "subledger": verified["subledger"], "gl": verified["gl"], "validated_at": now()}
