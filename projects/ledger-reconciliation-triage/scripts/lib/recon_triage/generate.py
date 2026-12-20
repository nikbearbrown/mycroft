"""Seeded synthetic AR subledger + GL extracts with planted breaks (Sprint 3).

Every planted break produces exactly one item in the exception queue, and the
generator records its true class in an answer key. Class designs follow
Chapter 7 of the Mycroft book:

- timing_difference  A receipt posted to the subledger at month-end whose GL
                     entry lands next period (absent from this GL extract).
- mapping_error      The GL entry exists but hit the wrong account
                     (1210-OTHER-RECEIVABLES instead of the AR control account).
- duplicate          The same transaction posted twice under a DIFFERENT id
                     (same-id duplicates halt the run at step 3, per Chapter 7),
                     on the subledger side or the GL side.
- missing_support    A manual GL adjustment with no subledger record, or a
                     subledger item with no supporting document reference.
- unexplained        A one-sided item that fits none of the above.

`noise` is the share of breaks given a misleading cue (a timing difference
dated mid-month, a missing-support item that still carries an invoice id, an
unexplained item dated at month-end ...). Without noise the classes would be
separable by construction and any evaluation would be meaningless.
"""

from __future__ import annotations

import calendar
import csv
import json
import random
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

from .keys import exception_key

ENTITY = "ACME-US"
CONTROL_ACCOUNT = "1200-AR-CONTROL"
WRONG_ACCOUNT = "1210-OTHER-RECEIVABLES"
CLASSES = ("timing_difference", "mapping_error", "duplicate", "missing_support", "unexplained")

SL_FIELDS = ["txn_id", "customer_id", "invoice_id", "posting_date", "period", "amount",
             "currency", "description", "source_system"]
GL_FIELDS = ["entry_id", "account", "posting_date", "period", "amount", "currency",
             "description", "journal_ref", "txn_id"]


@dataclass
class Dataset:
    period: str
    subledger: list = field(default_factory=list)
    gl: list = field(default_factory=list)
    truth: list = field(default_factory=list)


class _Gen:
    def __init__(self, seed: int, period: str):
        self.r = random.Random(seed)
        self.period = period
        y, m = map(int, period.split("-"))
        self.year, self.month = y, m
        self.last_day = calendar.monthrange(y, m)[1]
        # Draw ids from shuffled pools so planted items are not sequential giveaways.
        self.txn_pool = self.r.sample(range(10000, 99999), 2000)
        self.inv_pool = self.r.sample(range(10000, 99999), 2000)
        self.entry_seq = 0

    def day(self, lo: int, hi: int) -> date:
        return date(self.year, self.month, self.r.randint(lo, min(hi, self.last_day)))

    def txn_id(self) -> str:
        return f"AR-{self.txn_pool.pop():05d}"

    def invoice_id(self) -> str:
        return f"INV-{self.inv_pool.pop():05d}"

    def amount(self, kind: str) -> Decimal:
        cents = self.r.randint(5_000, 2_500_000)  # $50.00 .. $25,000.00
        value = Decimal(cents) / 100
        return value if kind == "Invoice issued" else -value

    def kind(self) -> str:
        return self.r.choices(["Invoice issued", "Payment received", "Credit memo"],
                              weights=[60, 35, 5])[0]

    def sl_row(self, d: date, kind: str | None = None, invoice: bool = True, amount=None,
               customer=None, txn=None, invoice_id=None) -> dict:
        kind = kind or self.kind()
        return {
            "txn_id": txn or self.txn_id(),
            "customer_id": customer or f"C-{self.r.randint(1, 60):03d}",
            "invoice_id": (invoice_id or self.invoice_id()) if invoice else "",
            "posting_date": d.isoformat(),
            "period": self.period,
            "amount": amount if amount is not None else self.amount(kind),
            "currency": "USD",
            "description": kind,
            "source_system": "billing",
        }

    def gl_row(self, sl: dict | None, d: date, account=CONTROL_ACCOUNT, amount=None,
               description=None, journal_ref=None, txn_id="__from_sl__") -> dict:
        return {
            "_order": (d.isoformat(), self.r.random()),
            "account": account,
            "posting_date": d.isoformat(),
            "period": self.period,
            "amount": amount if amount is not None else sl["amount"],
            "currency": "USD",
            "description": description if description is not None else sl["description"],
            "journal_ref": journal_ref or f"AR-INTERFACE-{d.strftime('%Y%m%d')}",
            "txn_id": (sl["txn_id"] if sl else "") if txn_id == "__from_sl__" else txn_id,
        }


def generate(seed: int = 42, period: str = "2026-10", n_clean: int = 300,
             per_class: int = 8, noise: float = 0.15) -> Dataset:
    g = _Gen(seed, period)
    ds = Dataset(period=period)
    gl_rows: list[dict] = []
    pending_truth: list[tuple] = []  # (class, side, sl_row|None, gl_row|None, noisy)

    def gl_date_for(sl_date: date) -> date:
        # GL interface usually posts the same day, sometimes the next day (same period).
        return min(date.fromordinal(sl_date.toordinal() + g.r.choice([0, 0, 0, 1])),
                   date(g.year, g.month, g.last_day))

    # Clean, matching pairs.
    for _ in range(n_clean):
        sl = g.sl_row(g.day(1, g.last_day))
        ds.subledger.append(sl)
        gl_rows.append(g.gl_row(sl, gl_date_for(date.fromisoformat(sl["posting_date"]))))

    def noisy() -> bool:
        return g.r.random() < noise

    for _ in range(per_class):
        # timing_difference: subledger-only, month-end; GL posts next period.
        n = noisy()
        sl = g.sl_row(g.day(1, 26) if n else g.day(g.last_day - 1, g.last_day), kind="Payment received")
        ds.subledger.append(sl)
        pending_truth.append(("timing_difference", "subledger_only", sl, None, n))

        # mapping_error: GL entry on the wrong account.
        n = noisy()
        sl = g.sl_row(g.day(1, g.last_day))
        ds.subledger.append(sl)
        gl = g.gl_row(sl, gl_date_for(date.fromisoformat(sl["posting_date"])), account=WRONG_ACCOUNT,
                      txn_id="" if n else "__from_sl__",          # noise: interface lost the reference
                      journal_ref=f"JE-{g.r.randint(1000, 9999)}")
        gl_rows.append(gl)
        pending_truth.append(("mapping_error", "both_mismatch", sl, gl, n))

    for i in range(per_class):
        # duplicate: alternate subledger-side and GL-side.
        n = noisy()
        sl = g.sl_row(g.day(1, g.last_day - 1), kind="Invoice issued")
        ds.subledger.append(sl)
        first_gl = g.gl_row(sl, date.fromisoformat(sl["posting_date"]))
        gl_rows.append(first_gl)
        if i % 2 == 0:
            d = date.fromisoformat(sl["posting_date"])
            if n:
                d = date.fromordinal(d.toordinal() + 1)
            dup = g.sl_row(d, kind="Invoice issued", amount=sl["amount"], customer=sl["customer_id"],
                           invoice_id=sl["invoice_id"])
            ds.subledger.append(dup)
            pending_truth.append(("duplicate", "subledger_only", dup, None, n))
        else:
            dup = g.gl_row(sl, date.fromisoformat(sl["posting_date"]))
            dup["_order"] = (first_gl["_order"][0], 2.0)  # always posted after the original
            if n:
                dup["journal_ref"] = f"JE-{g.r.randint(1000, 9999)}"
            gl_rows.append(dup)
            pending_truth.append(("duplicate", "gl_only", None, dup, n))

    for i in range(per_class):
        n = noisy()
        if i % 2 == 0:
            # missing_support: manual GL adjustment with no subledger record.
            kind = g.kind()
            gl = g.gl_row(None, g.day(1, g.last_day), amount=g.amount(kind),
                          description="Manual adjustment", journal_ref=f"MJE-{g.r.randint(100, 999)}",
                          txn_id="")
            gl_rows.append(gl)
            pending_truth.append(("missing_support", "gl_only", None, gl, n))
        else:
            # missing_support: subledger item with no supporting document (noise: invoice id present
            # but the document behind it cannot be found, which no data cue reveals).
            sl = g.sl_row(g.day(1, g.last_day), kind="Payment received", invoice=n)
            ds.subledger.append(sl)
            pending_truth.append(("missing_support", "subledger_only", sl, None, n))

    for i in range(per_class):
        n = noisy()
        if i % 2 == 0:
            sl = g.sl_row(g.day(g.last_day - 1, g.last_day) if n else g.day(3, 25))
            ds.subledger.append(sl)
            pending_truth.append(("unexplained", "subledger_only", sl, None, n))
        else:
            kind = g.kind()
            gl = g.gl_row(None, g.day(1, g.last_day), amount=g.amount(kind), description=kind,
                          txn_id=f"AR-{g.r.randint(100000, 999999)}")  # reference to nothing
            gl_rows.append(gl)
            pending_truth.append(("unexplained", "gl_only", None, gl, n))

    # Assign GL entry ids in posting order (a later duplicate always gets the higher id).
    gl_rows.sort(key=lambda r: r["_order"])
    for idx, row in enumerate(gl_rows, start=1):
        row["entry_id"] = f"GL-{500000 + idx * 7:06d}"
    for row in gl_rows:
        row.pop("_order")
    ds.gl = gl_rows

    g.r.shuffle(ds.subledger)
    for cls, side, sl, gl, n in pending_truth:
        sl_id = sl["txn_id"] if sl else None
        gl_id = gl["entry_id"] if gl else None
        ds.truth.append({"key": exception_key(side, sl_id, gl_id), "side": side,
                         "subledger_txn_id": sl_id, "gl_entry_id": gl_id,
                         "true_class": cls, "noisy_cue": n})
    ds.truth.sort(key=lambda t: t["key"])
    return ds


def _total(rows) -> str:
    return str(sum((Decimal(str(r["amount"])) for r in rows), Decimal("0.00")))


def write(ds: Dataset, out_dir: Path, key_path: Path, seed: int, params: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, rows, fields in (("subledger.csv", ds.subledger, SL_FIELDS), ("gl.csv", ds.gl, GL_FIELDS)):
        with open(out_dir / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for row in rows:
                w.writerow({k: ("" if row[k] is None else str(row[k])) for k in fields})
    last_day = calendar.monthrange(*map(int, ds.period.split("-")))[1]
    manifest = {
        "entity": ENTITY,
        "control_account": CONTROL_ACCOUNT,
        "period": ds.period,
        "as_of": f"{ds.period}-{last_day:02d}T23:59:00",
        "mode": "sample",
        "subledger": {"file": "subledger.csv", "source_system": "billing",
                      "entity": ENTITY, "period": ds.period,
                      "row_count": len(ds.subledger), "system_reported_total": _total(ds.subledger)},
        "gl": {"file": "gl.csv", "source_system": "erp-gl",
               "entity": ENTITY, "period": ds.period, "account_filter": "12xx receivables",
               "row_count": len(ds.gl), "system_reported_total": _total(ds.gl)},
        "generator": {"seed": seed, **params},
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    key = {
        "dataset": str(out_dir.as_posix()),
        "seed": seed,
        "params": params,
        "counts": {c: sum(t["true_class"] == c for t in ds.truth) for c in CLASSES},
        "items": ds.truth,
    }
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8", newline="\n")
