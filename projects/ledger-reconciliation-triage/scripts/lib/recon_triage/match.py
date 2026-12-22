"""Step 4 (Sprint 5): deterministic matching with dbt on DuckDB.

Loads step 3's verified records into a DuckDB file, runs `dbt build` (models AND
tests), and turns the exception_queue model into validated ExceptionItem records.
No model, no guessing: a row either matches exactly or it goes to the queue.
"""

from __future__ import annotations

import os
from pathlib import Path

import duckdb

from .schema import ExceptionItem
from .steps import Halt, now

DBT_DIR = Path(__file__).resolve().parents[3] / "dbt"


def load_duckdb(verified: dict, db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    try:
        con.execute("""create table subledger (txn_id varchar, customer_id varchar, invoice_id varchar,
            posting_date date, period varchar, amount decimal(15,2), currency varchar,
            description varchar, source_system varchar)""")
        con.execute("""create table gl (entry_id varchar, account varchar, posting_date date,
            period varchar, amount decimal(15,2), currency varchar, description varchar,
            journal_ref varchar, txn_id varchar)""")
        con.executemany("insert into subledger values (?,?,?,?,?,?,?,?,?)",
                        [[r[k] for k in ("txn_id", "customer_id", "invoice_id", "posting_date", "period",
                                         "amount", "currency", "description", "source_system")]
                         for r in verified["subledger"]])
        con.executemany("insert into gl values (?,?,?,?,?,?,?,?,?)",
                        [[r[k] for k in ("entry_id", "account", "posting_date", "period", "amount",
                                         "currency", "description", "journal_ref", "txn_id")]
                         for r in verified["gl"]])
        con.execute("create table run_meta as select ? as entity, ? as period, ? as control_account",
                    [verified["entity"], verified["period"], verified["control_account"]])
    finally:
        con.close()


def run_dbt(db_path: Path) -> None:
    from dbt.cli.main import dbtRunner

    os.environ["RECON_DUCKDB"] = str(db_path.resolve())
    os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"
    res = dbtRunner().invoke(["build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR),
                              "--quiet", "--no-use-colors"])
    if not res.success:
        failed = []
        for r in (res.result or []):
            if str(getattr(r, "status", "")).lower() not in ("pass", "success"):
                failed.append(f"dbt {r.node.resource_type} {r.node.name}: {r.status} {r.message or ''}".strip())
        raise Halt("transform-quality-check", failed or [f"dbt build failed: {res.exception}"])


def deterministic_match(verified: dict, db_path: Path) -> dict:
    load_duckdb(verified, db_path)
    run_dbt(db_path)
    con = duckdb.connect(str(db_path))
    try:
        matched = con.execute("select count(*) from int_exact_matches").fetchone()[0]
        rows = con.execute("""select exception_key, side, subledger_txn_id, gl_entry_id,
                                     cast(amount_difference as varchar), period
                              from exception_queue order by exception_key""").fetchall()
        sl_total = con.execute("select count(*) from stg_subledger").fetchone()[0]
        gl_ctrl = con.execute("select count(*) from stg_gl where is_control_account").fetchone()[0]
    finally:
        con.close()

    items = []
    for key, side, sl_id, gl_id, diff, period in rows:
        item = ExceptionItem(exception_id=key, side=side, subledger_txn_id=sl_id, gl_entry_id=gl_id,
                             amount_difference=diff, period=period, first_seen_period=period)
        items.append(item.model_dump(mode="json"))

    by_side = {s: sum(i["side"] == s for i in items) for s in ("subledger_only", "gl_only", "both_mismatch")}
    return {"step": "transform-quality-check", "period": verified["period"], "matched_count": matched,
            "exception_count": len(items), "exceptions_by_side": by_side,
            "control_check": {"subledger_rows": sl_total, "gl_control_rows": gl_ctrl,
                              "dbt_tests": "all passed"},
            "carried_forward": 0, "carry_forward_note": "two-period aging arrives in Sprint 7",
            "duckdb": db_path.as_posix(), "exceptions": items, "generated_at": now()}
