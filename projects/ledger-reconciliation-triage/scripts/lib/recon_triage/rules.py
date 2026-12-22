"""Step 5, part 2 (Sprint 5): the hand-written rules baseline.

One Suggestion per exception item, source "rules". The rules are deliberately
simple and readable: they are the bar XGBoost and the LLM must beat (Sprint 6).
When no rule fires, the baseline abstains ("unexplained"), because a residual
guess is worse than an honest "I don't know".

Rules come from Chapter 7's definitions of the five classes. They were written
by the same person who wrote the data generator, so on the dev set they are
optimistic by construction; the held-out test set (more noise) is the fair test.
"""

from __future__ import annotations

import calendar

import duckdb
import pandas as pd

from .schema import ExceptionClass as C, Suggestion, SuggestionSource


def _context(db_path: str) -> dict:
    con = duckdb.connect(db_path)
    try:
        ctx = {
            "sl": con.execute("select * from stg_subledger").df().set_index("txn_id"),
            "gl": con.execute("select * from stg_gl").df().set_index("entry_id"),
            "matched_txn": set(con.execute("select txn_id from int_exact_matches").df()["txn_id"]),
            "period": con.execute("select period from run_meta").fetchone()[0],
        }
    finally:
        con.close()
    y, m = map(int, ctx["period"].split("-"))
    ctx["last_day"] = calendar.monthrange(y, m)[1]
    return ctx


def _suggest(cls: C, evidence: str, abstained: bool = False) -> Suggestion:
    return Suggestion(source=SuggestionSource.RULES, suggested_class=cls, evidence=evidence,
                      abstained=abstained, confidence=None)


def _subledger_only(row, txn_id: str, ctx: dict, cands: pd.DataFrame) -> Suggestion:
    sl = ctx["sl"]
    # 1. Duplicate: another subledger row with the same customer, invoice and amount that DID match.
    if pd.notna(row["invoice_id"]):
        twins = sl[(sl["customer_id"] == row["customer_id"]) & (sl["invoice_id"] == row["invoice_id"])
                   & (sl["amount"] == row["amount"])]
        twins = [t for t in twins.index if t != txn_id and t in ctx["matched_txn"]]
        if twins:
            return _suggest(C.DUPLICATE, f"Same customer, invoice and amount as {twins[0]}, which already "
                                         f"matched the GL. Possible double posting.")
    # 2. Mapping error: Splink found the same transaction on a non-control GL account.
    hits = cands[(cands["subledger_txn_id"] == txn_id) & (~cands["gl_is_control"].astype(bool))]
    if not hits.empty:
        h = hits.iloc[0]
        return _suggest(C.MAPPING_ERROR, f"Near-match {h['gl_entry_id']} on {h['gl_account']} "
                                         f"(match probability {h['match_probability']}). Posted to the wrong account?")
    # 3. Missing support: no supporting document reference at all.
    if pd.isna(row["invoice_id"]):
        return _suggest(C.MISSING_SUPPORT, "No invoice or document reference on the subledger record.")
    # 4. Timing difference: posted in the last two days of the period.
    day = pd.Timestamp(row["posting_date"]).day
    if day >= ctx["last_day"] - 1:
        return _suggest(C.TIMING_DIFFERENCE, f"Posted on day {day} of {ctx['last_day']}; the GL entry may "
                                             f"land next period. Confirm it clears.")
    return _suggest(C.UNEXPLAINED, "No rule applies: mid-period subledger item with support and no GL entry.",
                    abstained=True)


def _gl_only(row, entry_id: str, ctx: dict) -> Suggestion:
    ref = row["journal_ref"] if pd.notna(row["journal_ref"]) else ""
    txn = row["txn_id"] if pd.notna(row["txn_id"]) else None
    # 1. Missing support: a manual adjustment with no subledger reference.
    if txn is None and (ref.startswith("MJE") or row["description"] == "Manual adjustment"):
        return _suggest(C.MISSING_SUPPORT, f"Manual journal {ref or '(no ref)'} with no subledger record.")
    # 2. Duplicate: the referenced transaction already matched another GL entry.
    if txn is not None and txn in ctx["matched_txn"]:
        return _suggest(C.DUPLICATE, f"References {txn}, which already matched another GL entry. "
                                     f"Possible second posting.")
    if txn is not None and txn not in ctx["sl"].index:
        return _suggest(C.UNEXPLAINED, f"References {txn}, which does not exist in the subledger.",
                        abstained=True)
    return _suggest(C.UNEXPLAINED, "No rule applies to this GL-only entry.", abstained=True)


def suggest_all(db_path: str, exceptions: list[dict], cands: pd.DataFrame) -> dict[str, Suggestion]:
    ctx = _context(db_path)
    out = {}
    for e in exceptions:
        if e["side"] == "both_mismatch":
            gl = ctx["gl"].loc[e["gl_entry_id"]]
            out[e["exception_id"]] = _suggest(
                C.MAPPING_ERROR, f"Same transaction id and amount found on {gl['account']}, not the control account.")
        elif e["side"] == "subledger_only":
            out[e["exception_id"]] = _subledger_only(ctx["sl"].loc[e["subledger_txn_id"]],
                                                     e["subledger_txn_id"], ctx, cands)
        else:
            out[e["exception_id"]] = _gl_only(ctx["gl"].loc[e["gl_entry_id"]], e["gl_entry_id"], ctx)
    return out
