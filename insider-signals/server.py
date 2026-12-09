"""
server.py — read-only MCP tools over committed outputs (recipe stage 7, REPORT).

The tools answer from three committed files only, each pinned by SHA-256:

  - reports/signal_report_<run>.md   the attested signal report (G6): clusters, labels, members, links
  - logs/run_<run>.json              the AGENT run log: counts, T_strong, inputs, attestation flag
  - logs/backtest_rule14.json        the Rule 14 backtest output, run once on 2026-12-08

Nothing is computed: no return, mean, p-value or count is derived here. Values are parsed or
copied from those files. The server never opens data/verified/, never imports the stages that
compute prices or returns (enrich, signals, backtest), and makes no network request. A file
whose hash differs from its pin, a report whose cluster counts disagree with the run log, or a
report table with columns other than the expected ones makes every tool refuse.

Tools (all read-only):
  get_cluster(cluster_id)           one cluster from the signal report, with members and filing links
  list_strong_clusters(...)         STRONG clusters, in report order, paged, optional signal-date range
  get_backtest_summary(window)      the Rule 14 results as computed, with the four caveats
  get_run_summary()                 run id, attestation status, counts and T_strong from the run log

Run:   python server.py            (stdio MCP server; needs fastmcp, requirements.txt)
       python server.py --check    (verify the pinned files and print counts; no MCP)

A new run or backtest needs new pins here, logged in logs/RUN_LOG.md.
This is research, not financial advice.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
RUN_ID = "isa-20261206T070023Z"

# name -> (path relative to ROOT, SHA-256 of the committed file)
SOURCES: dict[str, tuple[str, str]] = {
    "signal_report": (f"reports/signal_report_{RUN_ID}.md",
                      "5e83c73a8b679ea8643cc46e5a918d179ea163d73d0fcf588e252b7da3b6354c"),
    "run_log": (f"logs/run_{RUN_ID}.json",
                "549b07f82bcd74b87f624ac54950317d7f7ab84e798429924fafc5540b2ca2a2"),
    "backtest": ("logs/backtest_rule14.json",
                 "b87ee1ae2c2f56d572b22b4075fee1ea9eb9b5b2b5276dd69419103d5bd8a3bd"),
}

SIGNALS_HEADER = ("| Cluster | Label | Issuer (CIK) | Signal date | Score | Insiders | CEO/CFO | "
                  "10b5-1 plan/unknown buys | Members (filing date · owner CIKs · link) |")
REPORT_MUST_SAY = ("**Self-attested**", "This report contains no returns")
CLUSTER_ID_RE = re.compile(r"^C\d{5}$")
ISSUER_RE = re.compile(r"^(?P<name>.*) \((?P<cik>\d{10})\)$")
MEMBER_RE = re.compile(r"^(?P<after>\(after signal\) )?(?P<date>\d{4}-\d{2}-\d{2}) · (?P<ciks>\d{10}(?:, \d{10})*) · "
                       r"\[(?P<acc>\d{10}-\d{2}-\d{6})\]\((?P<url>https://www\.sec\.gov/Archives/edgar/data/\d+/\d{18}/)\)$")
RETURN_KEY_RE = re.compile(r"return|abnormal|entry|exit|spy|price", re.I)
WINDOWS = ("21d", "63d")
WINDOW_ROLE = {"21d": "primary", "63d": "secondary"}
MAX_LIMIT = 500
DISCLAIMER = "Research, not financial advice. G6 was a self-attestation (external review pending)."


class ServerError(Exception):
    """A refused request or a source that fails its checks."""


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ----------------------------------------------------------------------- reading the committed files

class Store:
    """Reads, checks and parses the pinned files once. Every tool goes through here."""

    def __init__(self, root: Path = ROOT, sources: dict[str, tuple[str, str]] | None = None):
        self.root = Path(root)
        self.sources = dict(SOURCES if sources is None else sources)
        self._raw: dict[str, bytes] = {}
        self._clusters: list[dict] | None = None
        self._header: dict | None = None

    def raw(self, name: str) -> bytes:
        if name not in self._raw:
            rel, pin = self.sources[name]
            path = self.root / rel
            try:
                data = path.read_bytes()
            except FileNotFoundError:
                raise ServerError(f"{rel}: not found") from None
            got = sha256_bytes(data)
            if got != pin:
                raise ServerError(f"{rel}: SHA-256 {got[:12]}… is not the pinned {pin[:12]}…; refusing to serve it")
            self._raw[name] = data
        return self._raw[name]

    def json(self, name: str) -> dict:
        return json.loads(self.raw(name).decode("utf-8"))

    def source_info(self, *names: str) -> list[dict]:
        return [{"file": self.sources[n][0], "sha256": self.sources[n][1]} for n in names]

    # --- signal report

    def _parse_report(self) -> None:
        text = self.raw("signal_report").decode("utf-8")
        for phrase in REPORT_MUST_SAY:
            if phrase not in text:
                raise ServerError(f"signal report does not say {phrase!r}; refusing to serve it")
        m = re.search(r"^- Run `(?P<run>[^`]+)` · (?P<date>\d{4}-\d{2}-\d{2})$", text, re.M)
        if not m:
            raise ServerError("signal report: no run line")
        self._header = {"run_id": m["run"], "run_date": m["date"]}
        lines = text.splitlines()
        try:
            start = lines.index("## Signals")
        except ValueError:
            raise ServerError("signal report: no Signals section") from None
        table = []
        for ln in lines[start + 1:]:
            if ln.startswith("## "):
                break
            if ln.startswith("|"):
                table.append(ln)
        if not table or table[0] != SIGNALS_HEADER:
            raise ServerError("signal report: Signals table columns are not the expected ones; refusing to serve it")
        clusters = []
        for ln in table[2:]:
            cells = [c.strip() for c in ln.strip().strip("|").split(" | ")]
            if len(cells) != 9:
                raise ServerError(f"signal report: row with {len(cells)} cells: {ln[:80]}")
            if not cells[0]:
                continue                                  # a model-note row (none in v1 reports)
            clusters.append(self._parse_row(cells))
        self._clusters = clusters
        self._check_counts()

    @staticmethod
    def _parse_row(cells: list[str]) -> dict:
        cid, label, issuer, signal, score, n_ins, ceo, plan, members = cells
        if not CLUSTER_ID_RE.match(cid) or label not in ("STRONG", "WATCH"):
            raise ServerError(f"signal report: bad cluster row {cid!r} {label!r}")
        im = ISSUER_RE.match(issuer)
        if not im or ceo not in ("yes", "no"):
            raise ServerError(f"signal report: bad row for {cid}")
        mem = []
        for part in members.split("<br>"):
            mm = MEMBER_RE.match(part)
            if not mm:
                raise ServerError(f"signal report: bad member in {cid}: {part[:80]}")
            mem.append({"filing_date": mm["date"], "owner_ciks": mm["ciks"].split(", "),
                        "accession": mm["acc"], "filing_url": mm["url"], "after_signal": bool(mm["after"])})
        date.fromisoformat(signal)
        return {"cluster_id": cid, "label": label, "issuer_name": im["name"], "issuer_cik": im["cik"],
                "signal_date": signal, "score": score, "n_insiders": int(n_ins), "has_ceo_or_cfo": ceo == "yes",
                "n_plan_or_unknown_buys": int(plan), "members": mem}

    def _check_counts(self) -> None:
        run = self.json("run_log")
        if run.get("run_id") != self._header["run_id"]:
            raise ServerError("signal report and run log name different runs")
        if run.get("attested") is not True:
            raise ServerError("run log: run is not attested; refusing to serve its report")
        want = run["counts"]["combined"]
        got = {"clusters": len(self._clusters),
               "STRONG": sum(c["label"] == "STRONG" for c in self._clusters),
               "WATCH": sum(c["label"] == "WATCH" for c in self._clusters)}
        for k, v in got.items():
            if want.get(k) != v:
                raise ServerError(f"signal report has {v} {k}; run log says {want.get(k)}; refusing to serve it")
        ids = [c["cluster_id"] for c in self._clusters]
        if len(set(ids)) != len(ids):
            raise ServerError("signal report: duplicate cluster ids")

    def clusters(self) -> list[dict]:
        if self._clusters is None:
            self._parse_report()
        return self._clusters

    def header(self) -> dict:
        self.clusters()
        return self._header


def _no_return_keys(obj: Any, where: str) -> Any:
    """Defence in depth: a cluster answer never carries a return-like field."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if RETURN_KEY_RE.search(k):
                raise ServerError(f"{where}: field {k!r} looks like a return; refusing")
            _no_return_keys(v, where)
    elif isinstance(obj, list):
        for v in obj:
            _no_return_keys(v, where)
    return obj


# ----------------------------------------------------------------------- the tools (plain functions)

def get_cluster(store: Store, cluster_id: str) -> dict:
    cid = (cluster_id or "").strip().upper()
    if not CLUSTER_ID_RE.match(cid):
        raise ServerError(f"cluster id must look like C02794, got {cluster_id!r}")
    for c in store.clusters():
        if c["cluster_id"] == cid:
            out = copy.deepcopy(c)
            out.update(run_id=store.header()["run_id"], source=store.source_info("signal_report"),
                       note="Members marked after_signal are recorded but change neither score nor label (Rule 13). "
                            "No returns: see get_backtest_summary. " + DISCLAIMER)
            return _no_return_keys(out, cid)
    raise ServerError(f"{cid}: no such cluster in run {store.header()['run_id']}")


def _iso(v: str | None, name: str) -> str | None:
    if v in (None, ""):
        return None
    try:
        return date.fromisoformat(v).isoformat()
    except ValueError:
        raise ServerError(f"{name} must be YYYY-MM-DD, got {v!r}") from None


def list_strong_clusters(store: Store, limit: int = 50, offset: int = 0,
                         signal_date_from: str | None = None, signal_date_to: str | None = None) -> dict:
    if not isinstance(limit, int) or not 1 <= limit <= MAX_LIMIT:
        raise ServerError(f"limit must be 1 to {MAX_LIMIT}")
    if not isinstance(offset, int) or offset < 0:
        raise ServerError("offset must be 0 or more")
    lo, hi = _iso(signal_date_from, "signal_date_from"), _iso(signal_date_to, "signal_date_to")
    rows = [c for c in store.clusters() if c["label"] == "STRONG"
            and (lo is None or c["signal_date"] >= lo) and (hi is None or c["signal_date"] <= hi)]
    page = [{k: c[k] for k in ("cluster_id", "issuer_name", "issuer_cik", "signal_date", "score", "n_insiders",
                               "has_ceo_or_cfo")}
            | {"n_members": len(c["members"]), "n_members_after_signal": sum(m["after_signal"] for m in c["members"])}
            for c in rows[offset:offset + limit]]
    out = {"run_id": store.header()["run_id"], "total": len(rows), "offset": offset, "limit": limit,
           "signal_date_from": lo, "signal_date_to": hi, "clusters": page,
           "source": store.source_info("signal_report"),
           "note": "In report order. The signal-date range is inclusive and is not a Rule 11 period "
                   "(periods use the completing filing's data-set quarter). " + DISCLAIMER}
    return _no_return_keys(out, "list_strong_clusters")


def get_backtest_summary(store: Store, window: str | None = None) -> dict:
    if window not in (None, "", *WINDOWS):
        raise ServerError(f"window must be one of {WINDOWS} or omitted")
    b = store.json("backtest")
    wins = WINDOWS if not window else (window,)
    return {
        "generated_at": b["generated_at"], "script": b["script"], "script_sha256": b["script_sha256"],
        "inputs": copy.deepcopy(b["inputs"]), "t_strong": b["t_strong"], "eligible_buys": b["eligible_buys"],
        "windows": {w: {"role": WINDOW_ROLE[w], "results": copy.deepcopy(b["results"][w])} for w in wins},
        "caveats": copy.deepcopy(b["caveats"]),
        "how_to_read": ("Values are fractions (0.0084 = 0.84%), copied from the backtest output, never recomputed. "
                        "Abnormal return = stock return − SPY return over identical dates (Rule 7). Two-sided tests "
                        "of mean = 0; tests.entry_date is the main test, entry_month and issuer are sensitivities "
                        "(unadjusted). p_holm: Holm over the 9 main tests of each window."),
        "source": store.source_info("backtest"),
        "note": DISCLAIMER,
    }


def get_run_summary(store: Store) -> dict:
    run = store.json("run_log")
    store.clusters()                                   # report checks (hash, phrases, counts) must pass
    return {
        "run_id": run["run_id"], "run_date": run["run_date"], "attested": run["attested"],
        "attestation_record": Path(run["attestation_path"]).name, "self_attestation": True,
        "counts": copy.deepcopy(run["counts"]), "t_strong": run["t_strong"],
        "t_strong_limitation": run["t_strong_limitation"], "inputs": copy.deepcopy(run["inputs"]),
        "source": store.source_info("run_log", "signal_report"),
        "note": DISCLAIMER,
    }


# ----------------------------------------------------------------------- MCP wiring

READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}


def build_server(store: Store | None = None):
    from fastmcp import FastMCP
    from fastmcp.exceptions import ToolError

    store = store or Store()
    mcp = FastMCP("insider-signals", instructions=(
        "Read-only access to the committed outputs of the insider-signal-agent run and its Rule 14 backtest. "
        "Nothing is computed. " + DISCLAIMER))

    def guard(fn, *a, **kw):
        try:
            return fn(store, *a, **kw)
        except ServerError as e:
            raise ToolError(str(e)) from None

    @mcp.tool(name="get_cluster", annotations=READ_ONLY)
    def get_cluster_tool(cluster_id: str) -> dict:
        """One cluster from the attested signal report: label, issuer, signal date, score, insiders and every
        member filing with its SEC link. No returns."""
        return guard(get_cluster, cluster_id)

    @mcp.tool(name="list_strong_clusters", annotations=READ_ONLY)
    def list_strong_clusters_tool(limit: int = 50, offset: int = 0, signal_date_from: str | None = None,
                                  signal_date_to: str | None = None) -> dict:
        """STRONG clusters in report order, paged; optional inclusive signal-date range (YYYY-MM-DD). No returns."""
        return guard(list_strong_clusters, limit, offset, signal_date_from, signal_date_to)

    @mcp.tool(name="get_backtest_summary", annotations=READ_ONLY)
    def get_backtest_summary_tool(window: str | None = None) -> dict:
        """The Rule 14 backtest results as computed (21d primary, 63d secondary), with the survivorship,
        coverage, T_strong and price-exposure caveats."""
        return guard(get_backtest_summary, window)

    @mcp.tool(name="get_run_summary", annotations=READ_ONLY)
    def get_run_summary_tool() -> dict:
        """Run id, attestation status, funnel counts and T_strong for the attested run."""
        return guard(get_run_summary)

    return mcp


def check(store: Store | None = None, log=print) -> int:
    store = store or Store()
    try:
        cl = store.clusters()
        b = store.json("backtest")
    except ServerError as e:
        log(f"server: FAIL {e}")
        return 1
    for name, (rel, pin) in store.sources.items():
        log(f"server: {rel} SHA-256 {pin[:12]}… OK")
    log(f"server: run {store.header()['run_id']}: {len(cl)} clusters "
        f"({sum(c['label'] == 'STRONG' for c in cl)} STRONG); backtest {b['generated_at']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="verify the pinned files and print counts")
    a = ap.parse_args(argv)
    if a.check:
        return check()
    build_server().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
