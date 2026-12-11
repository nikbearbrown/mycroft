"""
fund_lookup.py — issuer lookup for PRE_REGISTRATION Rule 12 (investment-company issuers).

For every issuer of an in-scope eligible buy (Rules 1-6 and 10) it asks SEC's EDGAR submissions
API which fund-type forms the issuer CIK has filed, evaluates Rule 12's criteria, and writes
`data/verified/fund_lookup.csv` and `data/verified/fund_lookup_summary.json` (with the CSV's SHA-256).

What it guarantees
    - Same fair-access client as INGEST (`ingest.SecClient`): refuses to run without SEC_USER_AGENT
      (a name plus a contact email), at most `--rate` requests/second (default `ingest.DEFAULT_RATE`,
      1/s; 10/s or more is refused), 403/429/5xx back off and then HALT. One thread.
    - Every request is one line in `data/raw/fund_lookup/request_log.jsonl` (ts, url, status,
      elapsed_ms). The User-Agent value is never stored.
    - A failed lookup is `unknown`, never "not a fund": a 404 is recorded as unknown (http_status 404);
      a halt stops the run and records nothing for that issuer, so a re-run retries it. The criteria
      that need EDGAR (b, c) are `unknown` for such an issuer, and `is_fund` is `unknown` unless the
      name (a) or Schedule 12 (d) already decides it.
    - Checkpoint/resume: each completed lookup is appended to `data/raw/fund_lookup/lookups.jsonl`;
      a re-run skips issuers already there.
    - No price, return or outcome is read. The buys file is read for issuer CIK, issuer name,
      security title and the Rule 1-4 inputs only.

Rule 12 criteria (an issuer is a fund if any is true)
    (a) an issuer name used on one of its in-scope eligible buys matches NAME_PATTERNS;
    (b) EDGAR shows an N-CSR, N-CSRS, N-CEN or N-PORT filed on or after STUDY_START (2023-04-01,
        the first day of the study's first quarter);
    (c) EDGAR shows an N-54A (BDC election) and no N-54C (withdrawal) filed before STUDY_START, i.e.
        the election was in force at some time in the study period; the full filing history is
        searched (older pages are followed when the recent list holds any form in HISTORY_FORMS);
    (d) the issuer CIK is on SCHEDULE_12, each entry with a cited SEC filing.

Network: SEC only, this script only for this stage (P2). Standard library only.

Usage
    export SEC_USER_AGENT="Your Name your-email@example.org"
    python fund_lookup.py                 # look up, resume, write outputs
    python fund_lookup.py --check-schedule12  # confirm each Schedule 12 citation (a few requests)
    python fund_lookup.py --fetch-only    # look up and checkpoint under data/raw/ only
    python fund_lookup.py --finalize-only # rebuild the CSV and summary from lookups.jsonl (no requests)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, Mapping

import ingest

ROOT = Path(__file__).resolve().parent
BUYS_CSV = ROOT / "data" / "verified" / "insider_buys.csv"
LOOKUP_DIR = ROOT / "data" / "raw" / "fund_lookup"
CHECKPOINT_NAME = "lookups.jsonl"
REQUEST_LOG_NAME = "request_log.jsonl"
OUT_CSV = ROOT / "data" / "verified" / "fund_lookup.csv"
OUT_SUMMARY = ROOT / "data" / "verified" / "fund_lookup_summary.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
OLDER_PAGE_URL = "https://data.sec.gov/submissions/{name}"

# ----------------------------------------------------------------------- Rule 12 inputs (frozen)

STUDY_START = "2023-04-01"   # first day of 2023 Q2, the first study quarter
REGISTERED_FUND_FORMS = frozenset({"N-CSR", "N-CSRS", "N-CEN", "N-PORT"})
BDC_ELECTION, BDC_WITHDRAWAL = "N-54A", "N-54C"
# Seeing any of these in the recent list makes the script follow the older pages, so that an old
# N-54A is not missed. (Operating companies that once filed 40-APP/497 also trigger it; it only
# costs requests, it does not flag anything.)
HISTORY_FORMS = frozenset({"N-54A", "N-54C", "N-2", "N-2/A", "N-8A", "40-APP", "497", "POS 8C"})
RECORD_FORMS = REGISTERED_FUND_FORMS | HISTORY_FORMS

NAME_PATTERNS = (
    r"\bFUNDS?\b",
    r"\bBDC\b|BUSINESS DEVELOPMENT",
    r"\b(?:DIRECT|SECURED|SPECIALTY|STRATEGIC|MIDDLE MARKET|PRIVATE|SENIOR)\s+(?:LENDING|CREDIT)\b",
    r"SENIOR LOAN|FLOATING RATE|MUNICIPAL|TARGET TERM|\bCLOSED[- ]END",
)
_NAME_RES = tuple(re.compile(p) for p in NAME_PATTERNS)

# Schedule 12: issuers named by the owner and kept only with a cited SEC filing showing the issuer
# is a BDC or a registered fund. cik -> {"name", "form", "date", "accession", "url", "statement"}.
# Only issuers that criteria (a)-(c) cannot catch belong here. `--check-schedule12` re-fetches each
# cited filing's issuer record and confirms the form, date and accession.
SCHEDULE_12: dict[str, dict] = {
    "0000017313": {
        "name": "Capital Southwest Corp",
        "form": "10-K", "date": "2025-05-20", "accession": "0000017313-25-000042",
        "url": "https://www.sec.gov/Archives/edgar/data/17313/000001731325000042/cswc-20250331.htm",
        "statement": "an internally managed closed-end, non-diversified investment company that has "
                     "elected to be regulated as a business development company, or BDC, under the "
                     "Investment Company Act of 1940",
        "why_not_a_to_c": "BDC since before EDGAR: no N-54A on file; no N-CSR/N-CEN; name has no fund word",
    },
}


# ----------------------------------------------------------------------- pure logic

def name_matches(name: str) -> bool:
    n = " ".join((name or "").split()).upper()
    return any(r.search(n) for r in _NAME_RES)


def parse_submissions(doc: Mapping, since_form_filter: Iterable[str] = RECORD_FORMS) -> dict:
    """From one submissions JSON (recent or older page), the forms of interest:
    form -> {"count", "first": [date, accession], "last": [date, accession]}."""
    block = doc.get("filings", {}).get("recent", doc)   # older pages are the block itself
    keep = set(since_form_filter)
    out: dict[str, dict] = {}
    for form, date, acc in zip(block.get("form", []), block.get("filingDate", []),
                               block.get("accessionNumber", [])):
        if form not in keep:
            continue
        e = out.setdefault(form, {"count": 0, "first": [date, acc], "last": [date, acc]})
        e["count"] += 1
        if date < e["first"][0]:
            e["first"] = [date, acc]
        if date > e["last"][0]:
            e["last"] = [date, acc]
    return out


def merge_forms(a: dict, b: dict) -> dict:
    out = {k: {"count": v["count"], "first": list(v["first"]), "last": list(v["last"])} for k, v in a.items()}
    for form, v in b.items():
        e = out.setdefault(form, {"count": 0, "first": list(v["first"]), "last": list(v["last"])})
        e["count"] += v["count"]
        if v["first"][0] < e["first"][0]:
            e["first"] = list(v["first"])
        if v["last"][0] > e["last"][0]:
            e["last"] = list(v["last"])
    return out


def criterion_b(rec: Mapping) -> bool | None:
    if rec["status"] != "ok":
        return None
    return any(f in REGISTERED_FUND_FORMS and v["last"][0] >= STUDY_START for f, v in rec["forms"].items())


def criterion_c(rec: Mapping) -> bool | None:
    if rec["status"] != "ok":
        return None
    forms = rec["forms"]
    if BDC_ELECTION not in forms:
        return False
    if BDC_WITHDRAWAL not in forms:
        return True
    w = forms[BDC_WITHDRAWAL]["last"][0]
    if w >= STUDY_START:
        return True                      # withdrawn during or after the study period: a BDC in it
    return forms[BDC_ELECTION]["last"][0] > w     # withdrawn earlier, then re-elected


def evaluate(cik: str, names: Iterable[str], rec: Mapping) -> dict:
    """Rule 12 criteria for one issuer. b and c are None (unknown) when the lookup failed."""
    a = any(name_matches(n) for n in names)
    b, c, d = criterion_b(rec), criterion_c(rec), cik in SCHEDULE_12
    matched = [k for k, v in (("a_name", a), ("b_registered_fund", b), ("c_bdc_election", c),
                              ("d_schedule12", d)) if v is True]
    if matched:
        is_fund: bool | str = True
    elif b is None or c is None:
        is_fund = "unknown"          # a failed lookup is never "not a fund"
    else:
        is_fund = False
    return {"a": a, "b": b, "c": c, "d": d, "matched": matched, "is_fund": is_fund}


# ----------------------------------------------------------------------- fetching

def _read_json(resp) -> tuple[dict, str]:
    raw = b"".join(ingest.iter_body(resp))
    ingest._close(resp)
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def lookup_issuer(client: ingest.SecClient, cik: str, now: Callable[[], datetime]) -> dict:
    """One issuer's EDGAR record. 404 -> status unknown. Any other failure raises HaltError."""
    base = {"cik": cik, "fetched_at": ingest._iso(now())}
    resp = client.get(SUBMISSIONS_URL.format(cik=cik), allow_404=True)
    if resp is None:
        return {**base, "status": "unknown", "http_status": 404, "reason": "http_404", "forms": {},
                "pages_fetched": 0, "body_sha256": []}
    try:
        doc, sha = _read_json(resp)
    except (ValueError, UnicodeDecodeError) as err:
        return {**base, "status": "unknown", "http_status": 200, "reason": f"bad_json: {err}", "forms": {},
                "pages_fetched": 1, "body_sha256": []}
    forms = parse_submissions(doc)
    shas, pages = [sha], 1
    older = doc.get("filings", {}).get("files", [])
    if older and set(forms) & HISTORY_FORMS:
        for f in older:
            r = client.get(OLDER_PAGE_URL.format(name=f["name"]), allow_404=True)
            if r is None:     # a missing history page makes the issuer unknown, not complete
                return {**base, "status": "unknown", "http_status": 404, "reason": f"older_page_404:{f['name']}",
                        "forms": forms, "pages_fetched": pages, "body_sha256": shas}
            page, s = _read_json(r)
            forms = merge_forms(forms, parse_submissions(page))
            shas.append(s)
            pages += 1
    return {**base, "status": "ok", "http_status": 200, "reason": "", "pages_fetched": pages,
            "body_sha256": shas, "forms": forms, "sec_name": doc.get("name"),
            "sec_entity_type": doc.get("entityType"), "sec_sic": doc.get("sic")}


def verify_schedule12(client: ingest.SecClient) -> list[str]:
    """Re-fetch each Schedule 12 issuer's record; return problems (empty = every citation found)."""
    problems = []
    for cik, e in sorted(SCHEDULE_12.items()):
        resp = client.get(SUBMISSIONS_URL.format(cik=cik), allow_404=True)
        if resp is None:
            problems.append(f"{cik}: issuer record not found (404)")
            continue
        doc, _ = _read_json(resp)
        r = doc.get("filings", {}).get("recent", {})
        found = any(f == e["form"] and d == e["date"] and a == e["accession"]
                    for f, d, a in zip(r.get("form", []), r.get("filingDate", []), r.get("accessionNumber", [])))
        if not found:
            problems.append(f"{cik}: {e['form']} {e['date']} {e['accession']} not in the issuer's recent filings")
    return problems


# ----------------------------------------------------------------------- inputs / outputs

def load_issuers(buys_csv: Path = BUYS_CSV) -> dict[str, set[str]]:
    """cik -> issuer names used on its in-scope eligible buys (Rules 1-6 and 10). Identity and
    eligibility columns only; no price or return column is used."""
    import conformance
    import share_types
    csv.field_size_limit(1 << 30)
    out: dict[str, set[str]] = {}
    with open(buys_csv, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["repeats_original_buy"] or conformance._rule_excluded(r):
                continue
            if share_types.classify(r["security_title"])[0] != share_types.IN:
                continue
            out.setdefault(r["issuer_cik"], set()).add(r["issuer_name"])
    return out


def read_checkpoint(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            out[rec["cik"]] = rec
    return out


def run_lookups(issuers: Mapping[str, set[str]], client: ingest.SecClient, lookup_dir: Path,
                now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> dict:
    lookup_dir.mkdir(parents=True, exist_ok=True)
    cp = lookup_dir / CHECKPOINT_NAME
    done = read_checkpoint(cp)
    todo = [c for c in sorted(issuers) if c not in done]
    for i, cik in enumerate(todo, 1):
        rec = lookup_issuer(client, cik, now)
        with open(cp, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
        if i % 100 == 0:
            print(f"fund_lookup: {i}/{len(todo)} looked up", flush=True)
    return {"looked_up": len(todo), "skipped": len(issuers) - len(todo), "requests": client.requests_made}


CSV_COLUMNS = ["issuer_cik", "lookup_status", "http_status", "fetch_time_utc", "pages_fetched",
               "sec_entity_type", "sec_sic", "crit_a_name", "crit_b_registered_fund",
               "crit_c_bdc_election", "crit_d_schedule12", "criteria_matched", "is_fund",
               "forms_found", "reason"]


def _tri(v) -> str:
    return "unknown" if v is None else str(v).lower()


def build_rows(issuers: Mapping[str, set[str]], checkpoint: Mapping[str, dict]) -> list[dict]:
    rows = []
    for cik in sorted(issuers):
        rec = checkpoint.get(cik) or {"cik": cik, "status": "unknown", "http_status": "", "reason": "not_looked_up",
                                      "forms": {}, "fetched_at": "", "pages_fetched": 0}
        ev = evaluate(cik, issuers[cik], rec)
        forms = {f: {"n": v["count"], "last": v["last"][0], "last_accession": v["last"][1],
                     "first": v["first"][0], "first_accession": v["first"][1]}
                 for f, v in sorted(rec["forms"].items())}
        rows.append({"issuer_cik": cik, "lookup_status": rec["status"], "http_status": rec.get("http_status", ""),
                     "fetch_time_utc": rec.get("fetched_at", ""), "pages_fetched": rec.get("pages_fetched", 0),
                     "sec_entity_type": rec.get("sec_entity_type") or "", "sec_sic": rec.get("sec_sic") or "",
                     "crit_a_name": _tri(ev["a"]), "crit_b_registered_fund": _tri(ev["b"]),
                     "crit_c_bdc_election": _tri(ev["c"]), "crit_d_schedule12": _tri(ev["d"]),
                     "criteria_matched": ";".join(ev["matched"]), "is_fund": _tri(ev["is_fund"]),
                     "forms_found": json.dumps(forms, sort_keys=True, separators=(",", ":")),
                     "reason": rec.get("reason", "")})
    return rows


def sha256_file(path: Path) -> str:
    return ingest.sha256_file(path)


def write_outputs(issuers, checkpoint, out_csv: Path, out_summary: Path, rate: float,
                  request_log: Path, now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> dict:
    rows = build_rows(issuers, checkpoint)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    n_req = len(request_log.read_text(encoding="utf-8").splitlines()) if request_log.exists() else 0
    cnt = lambda col, val: sum(r[col] == val for r in rows)
    summary = {
        "generated_at": ingest._iso(now()),
        "issuers": len(rows),
        "csv": out_csv.name, "csv_sha256": sha256_file(out_csv),
        "script": "fund_lookup.py", "script_sha256": sha256_file(Path(__file__)),
        "rate_requests_per_second": rate, "user_agent_set": True, "workers": 1,
        "request_log": str(request_log.relative_to(ROOT)) if request_log.is_relative_to(ROOT) else str(request_log),
        "request_log_lines": n_req,
        "study_start": STUDY_START, "name_patterns": list(NAME_PATTERNS), "schedule_12_ciks": sorted(SCHEDULE_12),
        "lookup_ok": cnt("lookup_status", "ok"), "lookup_unknown": cnt("lookup_status", "unknown"),
        "is_fund_true": cnt("is_fund", "true"), "is_fund_false": cnt("is_fund", "false"),
        "is_fund_unknown": cnt("is_fund", "unknown"),
    }
    out_summary.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None, env: Mapping[str, str] = os.environ) -> int:
    ap = argparse.ArgumentParser(description="Rule 12 issuer lookup (EDGAR submissions API).")
    ap.add_argument("--rate", type=float, default=ingest.DEFAULT_RATE,
                    help=f"max requests/second (default {ingest.DEFAULT_RATE:g}; must be < {ingest.SEC_MAX_RATE:g})")
    ap.add_argument("--finalize-only", action="store_true", help="rebuild outputs from the checkpoint; no requests")
    ap.add_argument("--check-schedule12", action="store_true",
                    help="confirm each Schedule 12 citation against EDGAR (requests logged); write nothing")
    ap.add_argument("--fetch-only", action="store_true", help="look up and checkpoint under data/raw/ only; write no output file")
    ap.add_argument("--buys", type=Path, default=BUYS_CSV)
    ap.add_argument("--lookup-dir", type=Path, default=LOOKUP_DIR)
    ap.add_argument("--out-csv", type=Path, default=OUT_CSV)
    ap.add_argument("--out-summary", type=Path, default=OUT_SUMMARY)
    args = ap.parse_args(argv)
    try:
        ingest.check_rate(args.rate)
        issuers = load_issuers(args.buys)
        log = args.lookup_dir / REQUEST_LOG_NAME
        if args.check_schedule12:
            problems = verify_schedule12(ingest.SecClient(ingest.require_user_agent(env), args.rate, log))
            for pr in problems:
                print(f"FAIL  {pr}")
            print(f"fund_lookup: Schedule 12 {len(SCHEDULE_12)} issuer(s), "
                  f"{'all citations found' if not problems else f'{len(problems)} problem(s)'}")
            return 0 if not problems else 1
        if not args.finalize_only:
            client = ingest.SecClient(ingest.require_user_agent(env), args.rate, log)
            res = run_lookups(issuers, client, args.lookup_dir)
            print(f"fund_lookup: looked up {res['looked_up']} · resumed {res['skipped']} · "
                  f"{res['requests']} request(s) to SEC")
            if args.fetch_only:
                return 0
        s = write_outputs(issuers, read_checkpoint(args.lookup_dir / CHECKPOINT_NAME),
                          args.out_csv, args.out_summary, args.rate, log)
        print(f"fund_lookup: {s['issuers']} issuers · ok {s['lookup_ok']} · unknown {s['lookup_unknown']} · "
              f"fund true/false/unknown {s['is_fund_true']}/{s['is_fund_false']}/{s['is_fund_unknown']} · "
              f"csv sha256 {s['csv_sha256'][:16]}…")
        return 0
    except ingest.IngestError as err:
        print(f"fund_lookup: {err}", file=sys.stderr)
        return err.exit_code


if __name__ == "__main__":
    sys.exit(main())
