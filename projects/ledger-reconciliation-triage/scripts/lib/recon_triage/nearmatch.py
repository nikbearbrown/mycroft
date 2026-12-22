"""Step 5, part 1 (Sprint 5): near-match candidates with Splink.

For every one-sided subledger exception, Splink looks for GL entries that are
probably the same transaction even though they did not match exactly: same
amount, close posting date, similar description, with or without the txn_id.
A candidate is evidence for the human, never a match: nothing is cleared here.

The model's m/u parameters are FIXED in code, not trained, for two reasons:
  1. On a few dozen exceptions, EM training is unstable and not reproducible.
  2. Fixed, readable weights can be defended line by line in a review.
"""

from __future__ import annotations

import logging

import duckdb
import pandas as pd
from splink import DuckDBAPI, Linker, SettingsCreator, block_on
import splink.comparison_library as cl

logging.getLogger("splink").setLevel(logging.ERROR)

THRESHOLD = 0.80  # minimum match probability for a candidate to be reported


def _comparison_levels():
    """Hand-set m/u probabilities. m = P(level | same transaction), u = P(level | different)."""
    txn = cl.ExactMatch("txn_ref").configure(m_probabilities=[0.70, 0.30],
                                              u_probabilities=[0.0005, 0.9995])
    amount = cl.ExactMatch("amount").configure(m_probabilities=[0.97, 0.03],
                                                u_probabilities=[0.003, 0.997])
    days = cl.AbsoluteDateDifferenceAtThresholds(
        "posting_date", input_is_string=True, datetime_format="%Y-%m-%d",
        metrics=["day", "day"], thresholds=[1, 5],
    ).configure(m_probabilities=[0.70, 0.15, 0.12, 0.03], u_probabilities=[0.035, 0.035, 0.15, 0.78])  # same day, <=1, <=5, further
    desc = cl.ExactMatch("description").configure(m_probabilities=[0.90, 0.10],
                                                   u_probabilities=[0.40, 0.60])
    return [txn, amount, days, desc]


def candidates(db_path: str, exceptions: list[dict], threshold: float = THRESHOLD) -> pd.DataFrame:
    """Return near-match candidates: one row per (subledger exception, GL entry) pair."""
    sl_ids = [e["subledger_txn_id"] for e in exceptions if e["side"] == "subledger_only"]
    if not sl_ids:
        return pd.DataFrame(columns=["subledger_txn_id", "gl_entry_id", "match_probability",
                                     "gl_account", "gl_is_control"])
    con = duckdb.connect(db_path)
    try:
        left = con.execute(
            """select txn_id as unique_id, txn_id as txn_ref, cast(amount as varchar) as amount,
                      cast(posting_date as varchar) as posting_date, description
               from stg_subledger where txn_id in (select unnest(?))""", [sl_ids]).df()
        # The GL pool: every entry NOT already used by an exact match (any account).
        right = con.execute(
            """select g.entry_id as unique_id, g.txn_id as txn_ref, cast(g.amount as varchar) as amount,
                      cast(g.posting_date as varchar) as posting_date, g.description,
                      g.account, g.is_control_account
               from stg_gl g left join int_exact_matches m using (entry_id)
               where m.entry_id is null""").df()
    finally:
        con.close()
    if right.empty:
        return pd.DataFrame(columns=["subledger_txn_id", "gl_entry_id", "match_probability",
                                     "gl_account", "gl_is_control"])

    acct = right[["unique_id", "account", "is_control_account"]]
    right = right.drop(columns=["account", "is_control_account"])

    settings = SettingsCreator(
        link_type="link_only",
        comparisons=_comparison_levels(),
        blocking_rules_to_generate_predictions=[block_on("amount"), block_on("txn_ref")],
        probability_two_random_records_match=1 / max(len(right), 1),
    )
    db_api = DuckDBAPI()  # Splink's own in-memory DuckDB; the run's database is not touched
    sl_sdf = db_api.register(left, dataset_display_name="sl")
    gl_sdf = db_api.register(right, dataset_display_name="gl")
    linker = Linker([sl_sdf, gl_sdf], settings, log_level="ERROR")
    pred = linker.inference.predict(threshold_match_probability=threshold).as_pandas_dataframe()
    if pred.empty:
        return pd.DataFrame(columns=["subledger_txn_id", "gl_entry_id", "match_probability",
                                     "gl_account", "gl_is_control"])
    # Splink orders the pair by dataset; normalise so the subledger id is on the left.
    sl_set = set(sl_ids)
    rows = []
    for _, p in pred.iterrows():
        a, b = p["unique_id_l"], p["unique_id_r"]
        sl_id, gl_id = (a, b) if a in sl_set else (b, a)
        rows.append({"subledger_txn_id": sl_id, "gl_entry_id": gl_id,
                     "match_probability": round(float(p["match_probability"]), 4)})
    out = pd.DataFrame(rows).merge(acct, left_on="gl_entry_id", right_on="unique_id").drop(columns="unique_id")
    out = out.rename(columns={"account": "gl_account", "is_control_account": "gl_is_control"})
    return out.sort_values(["subledger_txn_id", "match_probability"], ascending=[True, False]).reset_index(drop=True)
