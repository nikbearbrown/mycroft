"""Signals (DESIGN.md §4.2, week 7): per company per quarter, and for the sector, computed by code from the closing
ledger an episode produced. No model writes a number here, and nothing here imports `eval/`: the signals are what the
tracker would publish, made only from what the tracker read.

Per company-quarter:

  total_debt            the ledger's total (the opening report's total moved by what the quarter changed), split into
                        bonds (itemised, in dollars), drawn loans, and the rest (total minus both; never negative)
  net_new_borrowing     dollars added minus dollars repaid or matured this quarter (engine meta); foreign-currency
                        changes are not converted and are counted separately
  maturity_wall         dollars of itemised bonds due within 12 and 24 months of the quarter end. Maturities are
                        known to the year only, so a bond counts when its year is at most the year of quarter end + 12
                        (or + 24) months — an upper bound, stated in the contract
  average_coupon        principal-weighted coupon of the fixed-rate dollar bonds held
  debt_vs_cash          the 12-month wall divided by cash, when the opening report's balance sheet stated cash
  debt_vs_capex         not computed in v1: capital spending is not read (null, with the reason)
  unannounced_share     not computed by the tracker: it needs the next report, which is the grader's (null)

Sector, per quarter end: bonds outstanding and net new borrowing summed over the companies, by group.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date

SCHEMA_VERSION = "1.0-draft"


def _plus_months(d: str, months: int) -> int:
    y, m = int(d[:4]), int(d[5:7])
    return date(y + (m - 1 + months) // 12, (m - 1 + months) % 12 + 1, 1).year


def _usd(i: dict) -> float:
    if i.get("amount_usd"):
        return float(i["amount_usd"])
    if (i.get("currency") or "USD") == "USD" and i.get("principal"):
        return float(i["principal"])
    return 0.0


def company_quarter(episode: dict) -> dict:
    """One signal record from an episode record (`run_week7.py` writes them: ledger, opening totals, readings)."""
    led = episode["ledger"]
    insts = led["instruments"]
    meta = led.get("meta", {})
    qe = episode["quarter_end"]
    bonds = [i for i in insts if i.get("kind") == "bond"]
    drawn = [i for i in insts if i.get("kind") == "facility" and i.get("drawn")]
    bonds_usd = sum(_usd(i) for i in bonds)
    drawn_usd = sum(float(i.get("principal") or 0) for i in drawn if (i.get("currency") or "USD") == "USD")
    total = (led.get("totals") or {}).get("total_debt")
    other = max(total - bonds_usd - drawn_usd, 0.0) if total is not None else None
    y12, y24 = _plus_months(qe, 12), _plus_months(qe, 24)
    wall12 = sum(_usd(i) for i in bonds if i.get("maturity_year") and i["maturity_year"] <= y12)
    wall24 = sum(_usd(i) for i in bonds if i.get("maturity_year") and i["maturity_year"] <= y24)
    fixed = [(i["coupon_pct"], _usd(i)) for i in bonds
             if i.get("coupon_pct") is not None and not i.get("floating") and _usd(i)]
    w = sum(a for _, a in fixed)
    avg = round(sum(c * a for c, a in fixed) / w, 4) if w else None
    cash = (episode.get("opening_totals") or {}).get("cash")
    net = meta.get("added_usd", 0.0) - meta.get("removed_usd", 0.0) - meta.get("swept_usd", 0.0)
    return {
        "schema_version": SCHEMA_VERSION,
        "company_cik": int(episode["cik"]), "company": episode.get("company"), "group": episode.get("group"),
        "quarter_end": qe, "episode": episode["episode"],
        "as_of": episode.get("cutoff"),
        "total_debt": {"usd": total, "bonds_usd": bonds_usd, "drawn_loans_usd": drawn_usd, "other_usd": other,
                       "basis": "opening report total moved by this quarter's applied changes" if total is not None
                       else None},
        "net_new_borrowing": {"usd": net, "added_usd": meta.get("added_usd", 0.0),
                              "repaid_usd": meta.get("removed_usd", 0.0), "matured_usd": meta.get("swept_usd", 0.0),
                              "foreign_changes_not_converted": meta.get("foreign_changes_not_in_total", 0)},
        "maturity_wall": {"next_12m_usd": wall12, "next_24m_usd": wall24,
                          "resolution": "year (bonds due in a year up to the year of quarter end + 12 or 24 months)"},
        "average_coupon_pct": avg,
        "debt_due_vs_cash": round(wall12 / cash, 4) if cash else None,
        "debt_vs_capex": None,
        "unannounced_share": None,
        "not_computed": {"debt_vs_capex": "capital spending is not read in v1",
                         "unannounced_share": "needs the next report (grading side)"}
                        | ({} if cash else {"debt_due_vs_cash": "no cash read from the opening report"}),
        "counts": {"bonds": len(bonds), "drawn_loans": len(drawn),
                   "open_questions": len(meta.get("questions", []))},
        "model_judgment": True,
        "provenance": {"opening_report": episode.get("opening", {}).get("adsh"),
                       "filings_read": [r["accession"] for r in episode.get("readings", [])]},
    }


def sector(records: list[dict]) -> list[dict]:
    """The AI debt index: per quarter end, bonds outstanding and net new borrowing, by group and in all."""
    by = defaultdict(lambda: defaultdict(lambda: {"companies": 0, "bonds_usd": 0.0, "net_new_borrowing_usd": 0.0,
                                                  "total_debt_usd": 0.0}))
    for r in records:
        for g in (r["group"], "all"):
            x = by[r["quarter_end"]][g]
            x["companies"] += 1
            x["bonds_usd"] += r["total_debt"]["bonds_usd"]
            x["net_new_borrowing_usd"] += r["net_new_borrowing"]["usd"]
            x["total_debt_usd"] += r["total_debt"]["usd"] or 0.0
    return [{"schema_version": SCHEMA_VERSION, "quarter_end": q, "groups": {g: dict(v) for g, v in gs.items()}}
            for q, gs in sorted(by.items())]
