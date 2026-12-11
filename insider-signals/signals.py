"""
signals.py — SIGNALS stage and gate G4: insider clusters, scores and STRONG / WATCH / SKIP labels.

Implements PRE_REGISTRATION.md Rules 1-6, 10, 12 (eligibility) and 13 (clusters, scores, labels).
Writes data/verified/clusters.json. Rule 14 (the backtest) is not run here.

What it guarantees
    - No return is read. `enriched_buys.csv` is read through a fixed list of columns (READ_COLUMNS):
      identity, dates, role, size and flags. Every price, return, window and price-status column is
      skipped at the reader, never parsed, and FORBIDDEN_COLUMN_RE refuses any read list that
      names one. clusters.json holds no return.
    - Inputs are pinned. Halts (exit 1, nothing written) if `enriched_buys.csv` does not match the
      SHA-256 in `enrich_summary.json`, if `fund_lookup.csv` does not match Rule 12's SHA-256 (also
      recorded in `fund_lookup_summary.json`), or if an eligible buy's issuer is missing from the fund
      file.
    - The values in this file match PRE_REGISTRATION.md: `--check-prereg` (gate G4) reads the
      registered text and compares; a normal run performs the same check first and halts on a mismatch.
    - Output is written to a temporary file and moved into place only after every check passes.

Rules as applied (PRE_REGISTRATION.md governs)
    Eligibility: Rule 2 first (a 4/A buy that repeats its original is dropped; the original carries
    it); then Rules 1, 3, 4 (`conformance._rule_excluded`); Rule 10 (`rule10_scope = in`); Rule 12
    (issuer `is_fund` false; `true` and `unknown` excluded, the unknown count reported).
    Rule 13, per issuer, eligible filings (accessions) in (FILING_DATE, accession) order:
      - anchor = first filing not yet assigned; window = filings with d0 <= FILING_DATE <= d0 + 30;
      - insiders = connected sets of owner CIKs (owners on one filing are one insider, and filings
        whose owner sets overlap are merged, transitively);
      - signal date = the first FILING_DATE in the window at which, with every filing up to and
        including that date, there are >= 2 insiders. Merging is evaluated with the filings known
        on each date only (look-ahead rule): a later filing never undoes an earlier signal;
      - a cluster assigns every filing in its window; the next anchor is the first filing after
        d0 + 30. No signal: no cluster, and the next filing becomes the anchor;
      - role weight per owner from its title (CEO / CFO words, FORMER excluded) and relationship;
        per insider the highest weight up to the signal date; size factor from the insider's
        summed shares x price up to the signal date; score = sum of weight x factor;
      - T_strong = nearest-rank 90th percentile of all clusters' scores; STRONG / WATCH; every
        eligible buy outside a cluster is SKIP.
    Completing filing (for Rule 14's cluster return): within the signal date, filings in accession
    order; the first after which the running count of insiders reaches 2. Every filing on the
    signal date is listed too.

Usage
    python signals.py                 # check G4, build clusters, write data/verified/clusters.json
    python signals.py --check-prereg  # gate G4 only: code values vs PRE_REGISTRATION.md (no data read)

Standard library only. No network.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Iterable, Iterator, Mapping

import conformance
import fund_lookup
import share_types

ROOT = Path(__file__).resolve().parent
ENRICHED_CSV = ROOT / "data" / "verified" / "enriched_buys.csv"
ENRICH_SUMMARY = ROOT / "data" / "verified" / "enrich_summary.json"
FUND_CSV = ROOT / "data" / "verified" / "fund_lookup.csv"
FUND_SUMMARY = ROOT / "data" / "verified" / "fund_lookup_summary.json"
OUT_JSON = ROOT / "data" / "verified" / "clusters.json"
PREREG = ROOT / "PRE_REGISTRATION.md"

# ----------------------------------------------------------------------- registered values (G4 checks these)

# Rule 12
FUND_LOOKUP_SHA256 = "ee8262ad1cd94bf87c2fab0d5a83c91f7e5e777364ced55082ae366d965ae6a7"
FUND_LOOKUP_SCRIPT_SHA256 = "eb375c4d8a78ad2e03f9c8e1b4fd1bd181c4fdb14486c494e63920d02ea09aad"
EXCLUDE_UNKNOWN_FUND = True

# Rule 13
WINDOW_DAYS = 30                       # inclusive: d0 <= FILING_DATE <= d0 + 30
MIN_CLUSTER_INSIDERS = 2
CEO_WORDS = ("CEO", "CHIEF EXECUTIVE", "PRINCIPAL EXECUTIVE OFFICER")
CFO_WORDS = ("CFO", "CHIEF FINANCIAL", "PRINCIPAL FINANCIAL OFFICER")
FORMER_WORD = "FORMER"
ROLE_WEIGHTS = {"CEO": Decimal("3"), "CFO": Decimal("3"), "other_officer": Decimal("1.5"),
                "director": Decimal("2"), "ten_percent_owner": Decimal("1"), "other": Decimal("0.5")}
# (lower bound in USD, factor), ascending; a value takes the factor of the highest bound it reaches
SIZE_BUCKETS = ((Decimal("0"), 0), (Decimal("25000"), 1), (Decimal("100000"), 2), (Decimal("1000000"), 3))
T_STRONG_PERCENTILE = 90               # nearest rank: the ceil(0.9 n)-th smallest score
STRONG_MIN_INSIDERS = 3
STRONG_MIN_INSIDERS_WITH_CEO_CFO = 2
NOT_STRONG_PLAN_STATUSES = frozenset({"plan", "unknown"})   # Rules 1 and 6

# Rule 11
PERIODS = (("2023q2-2024q2", "2023q2", "2024q2"), ("2024q3-2026q3", "2024q3", "2026q3"))

# ----------------------------------------------------------------------- what may be read

READ_COLUMNS = (
    "accession_number", "nonderiv_trans_sk", "document_type", "filing_date", "trans_date",
    "issuer_cik", "issuer_name", "owners", "shares", "price", "is_10b5_1",
    "private_purchase_flag", "espp_or_drip_flag", "source_quarter", "amendment_match",
    "repeats_original_buy", "rule10_scope", "security_title",
)
# `price` is the filed price per share (Rule 4 and size); everything ENRICH derived from market data is refused.
FORBIDDEN_COLUMN_RE = re.compile(
    r"return|entry|exit|spy|abnormal|window_status|price_status|_close|split|filed_vs|"
    r"filing_price_check|trade_ref|symbol", re.I)


class SignalsError(Exception):
    exit_code = 1


# ----------------------------------------------------------------------- inputs

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_buys(path: Path, columns: Iterable[str] = READ_COLUMNS) -> Iterator[dict]:
    """Rows of `path` projected onto `columns` only. Other fields are never parsed or kept."""
    columns = tuple(columns)
    bad = [c for c in columns if FORBIDDEN_COLUMN_RE.search(c)]
    if bad:
        raise SignalsError(f"refusing to read return or market-data columns: {bad}")
    csv.field_size_limit(1 << 30)
    with open(path, newline="", encoding="utf-8") as fh:
        rd = csv.reader(fh)
        header = next(rd)
        missing = [c for c in columns if c not in header]
        if missing:
            raise SignalsError(f"{path.name}: missing column(s) {missing}")
        idx = [(c, header.index(c)) for c in columns]
        for row in rd:
            yield {c: row[i] for c, i in idx}


def check_inputs(enriched: Path, enrich_summary: Path, fund_csv: Path, fund_summary: Path,
                 fund_sha_expected: str = FUND_LOOKUP_SHA256) -> dict:
    got_e = sha256_file(enriched)
    rec_e = json.loads(enrich_summary.read_text(encoding="utf-8")).get("enriched_buys_sha256")
    if got_e != rec_e:
        raise SignalsError(f"{enriched.name}: SHA-256 {got_e[:12]}… does not match enrich_summary.json ({str(rec_e)[:12]}…)")
    got_f = sha256_file(fund_csv)
    rec_f = json.loads(fund_summary.read_text(encoding="utf-8")).get("csv_sha256")
    if got_f != fund_sha_expected or got_f != rec_f:
        raise SignalsError(f"{fund_csv.name}: SHA-256 {got_f[:12]}… does not match Rule 12 "
                           f"({fund_sha_expected[:12]}…) and fund_lookup_summary.json ({str(rec_f)[:12]}…)")
    return {"enriched_buys_sha256": got_e, "fund_lookup_sha256": got_f}


def read_fund(path: Path) -> dict[str, str]:
    with open(path, newline="", encoding="utf-8") as fh:
        return {r["issuer_cik"]: r["is_fund"] for r in csv.DictReader(fh)}


def period_of(quarter: str) -> str:
    for name, lo, hi in PERIODS:
        if lo <= quarter <= hi:
            return name
    raise SignalsError(f"source_quarter {quarter!r} is outside the study period")


# ----------------------------------------------------------------------- eligibility (Rules 1-6, 10, 12)

def eligible_buys(rows: Iterable[Mapping], fund: Mapping[str, str]) -> tuple[list[dict], dict]:
    """Rule 2 first, then Rules 1/3/4, Rule 10, Rule 12. Each excluded buy is counted under the
    first rule that excludes it. Halts if an issuer that reaches Rule 12 is not in the fund file."""
    funnel = Counter()
    by_period: dict[str, Counter] = defaultdict(Counter)
    unknown_issuers: set[str] = set()
    out = []
    for r in rows:
        p = period_of(r["source_quarter"])
        funnel["verified_buys"] += 1
        by_period[p]["verified_buys"] += 1
        if r["repeats_original_buy"]:
            why = "rule2_repeat_collapsed"
        else:
            why = conformance._rule_excluded(r)
            if not why and r["rule10_scope"] != "in":
                why = "rule10_out_of_scope"
            if not why:
                if r["issuer_cik"] not in fund:
                    raise SignalsError(f"issuer {r['issuer_cik']} of eligible buy {r['accession_number']} "
                                       f"is missing from fund_lookup.csv")
                f = fund[r["issuer_cik"]]
                if f == "true":
                    why = "rule12_fund"
                elif f == "unknown":
                    why = "rule12_fund_unknown"
                    unknown_issuers.add(r["issuer_cik"])
                elif f != "false":
                    raise SignalsError(f"fund_lookup.csv: is_fund {f!r} for {r['issuer_cik']}")
        if why:
            funnel[why] += 1
            by_period[p][why] += 1
            continue
        funnel["eligible"] += 1
        by_period[p]["eligible"] += 1
        out.append(dict(r))
    return out, {"total": dict(funnel), "by_period": {k: dict(v) for k, v in sorted(by_period.items())},
                 "rule12_unknown_issuers": len(unknown_issuers)}


# ----------------------------------------------------------------------- Rule 13: roles, sizes

def _words_re(words: Iterable[str]) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(re.escape(w) for w in words) + r")\b")


_CEO_RE, _CFO_RE, _FORMER_RE = _words_re(CEO_WORDS), _words_re(CFO_WORDS), _words_re([FORMER_WORD])


def owner_role(owner: Mapping) -> tuple[Decimal, bool, bool]:
    """(weight, is_ceo, is_cfo) for one owner on one filing. A CEO/CFO title counts without the
    officer flag; a title containing FORMER is never CEO/CFO. Highest applicable weight wins."""
    title = " ".join((owner.get("title") or "").split()).upper()
    rel = set(owner.get("relationship") or [])
    former = bool(_FORMER_RE.search(title))
    is_ceo = not former and bool(_CEO_RE.search(title))
    is_cfo = not former and bool(_CFO_RE.search(title))
    w = [ROLE_WEIGHTS["other"]]
    if is_ceo:
        w.append(ROLE_WEIGHTS["CEO"])
    if is_cfo:
        w.append(ROLE_WEIGHTS["CFO"])
    if "officer" in rel:
        w.append(ROLE_WEIGHTS["other_officer"])
    if "director" in rel:
        w.append(ROLE_WEIGHTS["director"])
    if "ten_percent_owner" in rel:
        w.append(ROLE_WEIGHTS["ten_percent_owner"])
    return max(w), is_ceo, is_cfo


def size_factor(value: Decimal) -> int:
    f = SIZE_BUCKETS[0][1]
    for lo, fac in SIZE_BUCKETS:
        if value >= lo:
            f = fac
    return f


def t_strong(scores: list[Decimal]) -> Decimal | None:
    """Nearest-rank percentile: the ceil(p/100 * n)-th smallest score (1-based)."""
    if not scores:
        return None
    s = sorted(scores)
    k = -(-T_STRONG_PERCENTILE * len(s) // 100)
    return s[max(k, 1) - 1]


def is_strong(c: Mapping, threshold: Decimal | None) -> bool:
    return (threshold is not None and c["score"] >= threshold and c["score"] > 0
            and (c["n_insiders"] >= STRONG_MIN_INSIDERS
                 or (c["n_insiders"] >= STRONG_MIN_INSIDERS_WITH_CEO_CFO and c["has_ceo_or_cfo"]))
            and c["n_plan_or_unknown_buys"] == 0)


# ----------------------------------------------------------------------- Rule 13: clusters

@dataclass
class Filing:
    accession: str
    filing_date: date
    source_quarter: str
    owners: list[dict]
    buys: list[dict] = field(default_factory=list)

    @property
    def owner_ciks(self) -> frozenset[str]:
        return frozenset(o["cik"] for o in self.owners)


def filings_by_issuer(buys: Iterable[Mapping]) -> dict[str, list[Filing]]:
    acc: dict[tuple[str, str], Filing] = {}
    for b in buys:
        k = (b["issuer_cik"], b["accession_number"])
        if k not in acc:
            owners = json.loads(b["owners"])
            if not owners:
                raise SignalsError(f"{b['accession_number']}: no reporting owner")
            acc[k] = Filing(b["accession_number"], date.fromisoformat(b["filing_date"]), b["source_quarter"], owners)
        acc[k].buys.append(b)
    out: dict[str, list[Filing]] = defaultdict(list)
    for (issuer, _), f in acc.items():
        out[issuer].append(f)
    for fs in out.values():
        fs.sort(key=lambda f: (f.filing_date, f.accession))
    return dict(out)


def insiders_of(filings: Iterable[Filing]) -> list[list[Filing]]:
    """Connected components of filings whose owner-CIK sets overlap (union-find over CIKs)."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    filings = list(filings)
    for f in filings:
        ciks = sorted(f.owner_ciks)
        for c in ciks[1:]:
            parent[find(c)] = find(ciks[0])
        find(ciks[0])
    groups: dict[str, list[Filing]] = defaultdict(list)
    for f in filings:
        groups[find(next(iter(f.owner_ciks)))].append(f)
    return list(groups.values())


def _signal(window: list[Filing]) -> tuple[date, str] | None:
    """(signal date, completing accession) or None. Evaluated date by date with the filings known then."""
    dates = sorted({f.filing_date for f in window})
    for d in dates:
        known = [f for f in window if f.filing_date <= d]
        if len(insiders_of(known)) >= MIN_CLUSTER_INSIDERS:
            before = [f for f in window if f.filing_date < d]
            today = [f for f in window if f.filing_date == d]     # already in accession order
            for i in range(len(today)):
                if len(insiders_of(before + today[:i + 1])) >= MIN_CLUSTER_INSIDERS:
                    return d, today[i].accession
    return None


def _score_insider(group: list[Filing]) -> dict:
    weight, ceo, cfo, value = ROLE_WEIGHTS["other"], False, False, Decimal("0")
    for f in group:
        for o in f.owners:
            w, c1, c2 = owner_role(o)
            weight, ceo, cfo = max(weight, w), ceo or c1, cfo or c2
        for b in f.buys:
            value += Decimal(b["shares"]) * Decimal(b["price"])
    fac = size_factor(value)
    return {"owner_ciks": sorted({c for f in group for c in f.owner_ciks}),
            "accessions": [f.accession for f in group], "role_weight": weight, "is_ceo": ceo, "is_cfo": cfo,
            "value_usd": value, "size_factor": fac, "contribution": weight * fac}


def build_cluster(issuer: str, window: list[Filing], signal_date: date, completing: str) -> dict:
    at_signal = [f for f in window if f.filing_date <= signal_date]
    later = [f for f in window if f.filing_date > signal_date]
    insiders = sorted((_score_insider(g) for g in insiders_of(at_signal)), key=lambda i: i["owner_ciks"])
    buys_at = [b for f in at_signal for b in f.buys]
    comp = next(f for f in at_signal if f.accession == completing)
    return {
        "issuer_cik": issuer,
        "issuer_name": comp.buys[0]["issuer_name"],
        "anchor_date": window[0].filing_date.isoformat(),
        "window_end": (window[0].filing_date + timedelta(days=WINDOW_DAYS)).isoformat(),
        "signal_date": signal_date.isoformat(),
        "completing_accession": completing,
        "signal_date_accessions": [f.accession for f in at_signal if f.filing_date == signal_date],
        "source_quarter": comp.source_quarter,
        "period": period_of(comp.source_quarter),
        "n_insiders": len(insiders),
        "has_ceo_or_cfo": any(i["is_ceo"] or i["is_cfo"] for i in insiders),
        "n_plan_or_unknown_buys": sum(b["is_10b5_1"] in NOT_STRONG_PLAN_STATUSES for b in buys_at),
        "score": sum((i["contribution"] for i in insiders), Decimal("0")),
        "insiders": insiders,
        "members_at_signal": [{"accession": f.accession, "filing_date": f.filing_date.isoformat(),
                               "owner_ciks": sorted(f.owner_ciks),
                               "buys": [f"{b['accession_number']}#{b['nonderiv_trans_sk']}" for b in f.buys]}
                              for f in at_signal],
        "members_after_signal": [{"accession": f.accession, "filing_date": f.filing_date.isoformat(),
                                  "owner_ciks": sorted(f.owner_ciks),
                                  "buys": [f"{b['accession_number']}#{b['nonderiv_trans_sk']}" for b in f.buys]}
                                 for f in later],
        "n_buys_at_signal": len(buys_at),
        "n_buys_after_signal": sum(len(f.buys) for f in later),
    }


def find_clusters(issuer: str, filings: list[Filing]) -> tuple[list[dict], list[Filing]]:
    """Clusters for one issuer, and the filings left outside every cluster (SKIP)."""
    clusters, assigned, i, n = [], set(), 0, len(filings)
    while i < n:
        end = filings[i].filing_date + timedelta(days=WINDOW_DAYS)
        j = i
        while j < n and filings[j].filing_date <= end:
            j += 1
        window = filings[i:j]
        sig = _signal(window)
        if sig is None:
            i += 1
            continue
        clusters.append(build_cluster(issuer, window, *sig))
        assigned.update(f.accession for f in window)
        i = j
    return clusters, [f for f in filings if f.accession not in assigned]


def label_all(clusters: list[dict]) -> Decimal | None:
    t = t_strong([c["score"] for c in clusters])
    for c in clusters:
        c["label"] = "STRONG" if is_strong(c, t) else "WATCH"
    return t


# ----------------------------------------------------------------------- run

def _summ(clusters: list[dict], skip_buys: list[dict], eligible: list[dict], verified: int) -> dict:
    """Counts; the skip rate is reported over eligible buys (main) and over all verified buys."""
    lab = Counter(c["label"] for c in clusters)
    n_skip = len(skip_buys)
    return {"eligible_buys": len(eligible), "verified_buys": verified, "clusters": len(clusters),
            "STRONG": lab["STRONG"], "WATCH": lab["WATCH"], "SKIP_buys": n_skip,
            "buys_in_clusters": len(eligible) - n_skip,
            "skip_rate_of_eligible": round(n_skip / len(eligible), 6) if eligible else None,
            "skip_rate_of_verified": round(n_skip / verified, 6) if verified else None}


def _json_default(o):
    """Decimals as plain numbers without trailing zeros or exponent: 35.0 -> "35", 1.50 -> "1.5"."""
    if isinstance(o, Decimal):
        s = format(o.normalize(), "f")
        return "0" if s in ("-0", "0") else s
    raise TypeError(f"not JSON-serializable: {type(o).__name__}")


def run(enriched: Path = ENRICHED_CSV, enrich_summary: Path = ENRICH_SUMMARY, fund_csv: Path = FUND_CSV,
        fund_summary: Path = FUND_SUMMARY, out_json: Path = OUT_JSON, prereg: Path = PREREG,
        fund_sha_expected: str = FUND_LOOKUP_SHA256, check_prereg_first: bool = True) -> dict:
    if check_prereg_first:
        fails = [r for r in check_prereg(prereg) if not r["ok"]]
        if fails:
            raise SignalsError("G4: code differs from PRE_REGISTRATION.md: " + "; ".join(r["item"] for r in fails))
    hashes = check_inputs(enriched, enrich_summary, fund_csv, fund_summary, fund_sha_expected)
    fund = read_fund(fund_csv)
    eligible, funnel = eligible_buys(read_buys(enriched), fund)
    clusters, skip = [], []
    for issuer, fs in sorted(filings_by_issuer(eligible).items()):
        cs, left = find_clusters(issuer, fs)
        clusters += cs
        skip += [b for f in left for b in f.buys]
    t = label_all(clusters)
    clusters.sort(key=lambda c: (c["signal_date"], c["issuer_cik"]))
    for k, c in enumerate(clusters, 1):
        c["cluster_id"] = f"C{k:05d}"
    summary = {"combined": _summ(clusters, skip, eligible, funnel["total"]["verified_buys"])}
    for name, _, _ in PERIODS:
        summary[name] = _summ([c for c in clusters if c["period"] == name],
                              [b for b in skip if period_of(b["source_quarter"]) == name],
                              [b for b in eligible if period_of(b["source_quarter"]) == name],
                              funnel["by_period"].get(name, {}).get("verified_buys", 0))
    doc = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "script": "signals.py", "script_sha256": sha256_file(Path(__file__)),
        "inputs": {"enriched_buys.csv": hashes["enriched_buys_sha256"], "fund_lookup.csv": hashes["fund_lookup_sha256"],
                   "PRE_REGISTRATION.md": sha256_file(prereg)},
        "columns_read": list(READ_COLUMNS),
        "returns_read": False,
        "t_strong": t, "t_strong_rule": f"nearest-rank {T_STRONG_PERCENTILE}th percentile of {len(clusters)} cluster scores",
        "t_strong_limitation": "the threshold uses scores from the whole study period, including clusters after a given signal date",
        "funnel": funnel, "summary": summary, "clusters": clusters,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=out_json.parent, prefix=".clusters-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True, default=_json_default)
        fh.write("\n")
    os.chmod(tmp, 0o644)          # mkstemp creates 0600; the verified files are world-readable
    os.replace(tmp, out_json)
    return doc


# ----------------------------------------------------------------------- G4: code vs PRE_REGISTRATION.md

def _section(text: str, heading: str) -> str:
    m = re.search(rf"^#+ {re.escape(heading)}.*$", text, re.M)
    if not m:
        return ""
    nxt = re.search(r"^#{2,3} ", text[m.end():], re.M)
    return text[m.end(): m.end() + nxt.start()] if nxt else text[m.end():]


def _row(sec: str, first_cell: str) -> list[str]:
    for line in sec.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and cells and cells[0] == first_cell:
            return cells
    return []


def _ticks(s: str) -> tuple[str, ...]:
    return tuple(re.findall(r"`([^`]+)`", s))


def _money(s: str) -> list[Decimal]:
    return [Decimal(x.replace(",", "")) for x in re.findall(r"\$([\d,]+(?:\.\d+)?)", s)]


def check_prereg(path: Path = PREREG) -> list[dict]:
    """Each registered value parsed from PRE_REGISTRATION.md vs the value in code. Unparseable = fail."""
    text = path.read_text(encoding="utf-8")
    r12, r13, r25 = _section(text, "Rule 12"), _section(text, "Rule 13"), _section(text, "Rules 2–5")
    res: list[dict] = []

    def add(item, code, reg):
        res.append({"item": item, "code": code, "registered": reg, "ok": reg is not None and code == reg})

    def grab(pattern, sec, conv=lambda x: x, flags=0):
        m = re.search(pattern, sec, flags)
        return conv(m.group(1)) if m else None

    # Rules 3 and 4 (conformance._rule_excluded, probed at the boundary)
    days = grab(r"more than (\d+) calendar days", r25, int)
    floor = grab(r"below \$(\d+\.\d+)", r25, Decimal)

    def excl(lag, price):
        d = date(2025, 6, 30)
        return conformance._rule_excluded({"private_purchase_flag": "false", "espp_or_drip_flag": "false",
                                           "filing_date": d.isoformat(),
                                           "trans_date": (d - timedelta(days=lag)).isoformat(), "price": str(price)})
    code_days = 30 if (excl(30, 5) == "" and excl(31, 5) == "rule3_stale") else "differs"
    code_floor = Decimal("1.00") if (excl(1, "1.00") == "" and excl(1, "0.99") == "rule4_below_1") else "differs"
    add("Rule 3: stale if more than N calendar days", code_days, days)
    add("Rule 4: excluded below $X", code_floor, floor)

    # Rule 6
    add("Rules 1/6: plan statuses that block STRONG", sorted(NOT_STRONG_PLAN_STATUSES),
        sorted(x.replace("is_10b5_1 = ", "") for x in _ticks(grab(r"(no member up to the signal date with[^;.]*)", r13) or ""))
        or None)

    # Rule 10
    m = re.search(r"`share_types\.py` \(SHA-256 `([0-9a-f]{8})…([0-9a-f]{6})`", text)
    cur = sha256_file(Path(share_types.__file__))
    add("Rule 10: share_types.py SHA-256 (first 8 … last 6)", (cur[:8], cur[-6:]), (m.group(1), m.group(2)) if m else None)
    m = re.search(r"\*\*In scope:\*\* reasons ([^.]*)\.", text)
    add("Rule 10: in-scope reasons", sorted(set(share_types.IN_REASONS)),
        sorted(_ticks(m.group(1))) if m else None)

    # Rule 12
    add("Rule 12: fund_lookup.csv SHA-256", FUND_LOOKUP_SHA256,
        grab(r"`data/verified/fund_lookup\.csv`, SHA-256\s+`([0-9a-f]{64})`", r12))
    add("Rule 12: fund_lookup.py SHA-256 (registered = current file)", sha256_file(Path(fund_lookup.__file__)),
        grab(r"`fund_lookup\.py` SHA-256 `([0-9a-f]{64})`", r12))
    add("Rule 12: unknown lookups excluded", EXCLUDE_UNKNOWN_FUND,
        True if re.search(r"is_fund = unknown`.{0,80}its buys are \*\*also excluded\*\*", r12, re.S) else None)
    a_line = grab(r"(\*\*\(a\) Name\.\*\*.*?)(?=\n- \*\*\(b\))", r12, flags=re.S)
    add("Rule 12 (a): name patterns", list(fund_lookup.NAME_PATTERNS), list(_ticks(a_line)) if a_line else None)
    b_line = grab(r"(\*\*\(b\) Registered-fund filings\.\*\*.*?)(?=\n- \*\*\(c\))", r12, flags=re.S)
    add("Rule 12 (b): forms", sorted(fund_lookup.REGISTERED_FUND_FORMS),
        sorted(re.findall(r"N-[A-Z]+", b_line)) if b_line else None)
    add("Rule 12 (b)/(c): study start", fund_lookup.STUDY_START, grab(r"on or after\s+\*\*(\d{4}-\d{2}-\d{2})\*\*", r12))
    sched = {}
    for line in r12.splitlines():
        mm = re.match(r"\|\s*(\d{10})\s*\|[^|]*\|[^|]*accession (\d{10}-\d{2}-\d{6})", line)
        if mm:
            sched[mm.group(1)] = mm.group(2)
    add("Rule 12 (d): Schedule 12 CIKs and accessions", {k: v["accession"] for k, v in fund_lookup.SCHEDULE_12.items()},
        sched or None)

    # Rule 13
    add("Rule 13: window (calendar days after d0, inclusive)", WINDOW_DAYS,
        grab(r"\*d₀\* ≤ `FILING_DATE` ≤ \*d₀\* \+ (\d+) calendar days \(inclusive\)", r13, int))
    add("Rule 13: insiders needed for a cluster", MIN_CLUSTER_INSIDERS,
        grab(r"If the window holds ≥ (\d+) distinct insiders", r13, int))
    for label, key, words in (("CEO", "CEO", CEO_WORDS), ("CFO", "CFO", CFO_WORDS)):
        row = _row(r13, label)
        add(f"Rule 13: {label} title words", words, _ticks(row[1]) if len(row) == 3 else None)
        add(f"Rule 13: {label} weight", ROLE_WEIGHTS[key], Decimal(row[2]) if len(row) == 3 else None)
    for label, key in (("Other officer", "other_officer"), ("Director", "director"),
                       ("10% owner", "ten_percent_owner"), ("Other", "other")):
        row = _row(r13, label)
        add(f"Rule 13: {label} weight", ROLE_WEIGHTS[key], Decimal(row[2]) if len(row) == 3 else None)
    add("Rule 13: FORMER excludes CEO/CFO", FORMER_WORD, grab(r"A title containing `([A-Z]+)` does not count as CEO or CFO", r13))
    size_rows = [_row(r13, c) for c in ("under $25,000", "$25,000 to under $100,000",
                                         "$100,000 to under $1,000,000", "$1,000,000 and over")]
    reg_buckets = None
    if all(len(r) == 2 for r in size_rows):
        reg_buckets = tuple((Decimal("0") if r[0].startswith("under") else _money(r[0])[0], int(r[1]))
                            for r in size_rows)
    add("Rule 13: size buckets (lower bound, factor)", SIZE_BUCKETS, reg_buckets)
    add("Rule 13: no size relative to holdings", True, True if "No size relative to holdings is used" in r13 else None)
    add("Rule 13: T_strong percentile (nearest-rank)", T_STRONG_PERCENTILE,
        grab(r"\*\*(\d+)th percentile, nearest-rank\*\*", r13, int))
    add("Rule 13: STRONG needs score > 0", True, True if re.search(r"score ≥ T_strong; score > 0;", r13) else None)
    add("Rule 13: STRONG insiders (any / with CEO or CFO)", (STRONG_MIN_INSIDERS, STRONG_MIN_INSIDERS_WITH_CEO_CFO),
        (lambda m: (int(m.group(1)), int(m.group(2))) if m else None)(
            re.search(r"≥ (\d+) distinct insiders, or ≥ (\d+) including a CEO\s+or CFO", r13)))
    return res


# ----------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="SIGNALS (Rules 1-6, 10, 12, 13) and gate G4.")
    ap.add_argument("--check-prereg", action="store_true", help="G4: compare code values with PRE_REGISTRATION.md; read no data")
    args = ap.parse_args(argv)
    try:
        if args.check_prereg:
            rows = check_prereg()
            for r in rows:
                print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['item']}" + ("" if r["ok"] else f"  (code {r['code']!r}; registered {r['registered']!r})"))
            n_fail = sum(not r["ok"] for r in rows)
            print(f"signals --check-prereg: {len(rows) - n_fail} of {len(rows)} PASS")
            return 0 if n_fail == 0 else 1
        doc = run()
        s = doc["summary"]["combined"]
        print(f"signals: eligible {s['eligible_buys']} · clusters {s['clusters']} · STRONG {s['STRONG']} · "
              f"WATCH {s['WATCH']} · SKIP buys {s['SKIP_buys']} · T_strong {doc['t_strong']} → {OUT_JSON.name}")
        return 0
    except SignalsError as err:
        print(f"signals: HALT: {err}", file=sys.stderr)
        return err.exit_code


if __name__ == "__main__":
    sys.exit(main())
