"""
langgraph_pipeline.py — AGENT stage (recipe §6): gates → clusters → optional notes → review packet →
attestation gate (LangGraph interrupt) → report.

Graph
    conformance_gate ──(any check fails)──→ END            never analyze unverified data
          │
    cluster_score    (reads data/verified/clusters.json; labels come from SIGNALS, Rule 13)
          │
    research         (optional; skipped with --no-llm or when there is no STRONG/WATCH cluster)
          │
    review_packet    → reports/review_packet_<run_id>.md, marked NOT ATTESTED — NOT A REPORT
          │
    attestation_gate (interrupt; on resume checks logs/attestations/insider-signal-agent-<run_id>.md)
          │ attested                         │ not attested
    report → reports/signal_report_<run_id>.md     END, nothing reported

What it guarantees
    - The gate re-checks upstream evidence without reading any return: G2 (insider_buys.csv hash = the
      G2-cleared hash = conformance_summary.json; promoted, no failed check), G3 (enriched_buys.csv hash
      = the G3-cleared hash = enrich_summary.json; promoted, no failed check; enrich.py --check is not
      re-run here because it recomputes returns), Rule 12 (fund_lookup.csv hash), G4
      (signals.check_prereg all pass; clusters.json hash = the G4-cleared hash; its recorded inputs and
      signals.py hash match; returns_read false; no return-like key anywhere in it). Any failure ends the
      run; nothing is written.
    - No return is read or shown. The packet and report list clusters, labels, members and filing links.
    - Research notes (out of scope for v1; the v1 runs use --no-llm): at most one per STRONG/WATCH
      cluster, prefixed "Model judgment:", built only from that cluster's fields in the state, and dropped
      if they contain any digit (they may not add numbers). With no model available: no notes, logged.
    - No report without an attestation record in the SNICKERDOODLE format that names the run id and says
      it is a self-attestation (G6 reviewer during development). The report node re-checks it.
    - The run log in the state is append-only (operator.add reducer); it is also written to
      logs/run_<run_id>.json with the run's state (clusters omitted).
    - Checkpointer (recipe TODO 10): in-memory in tests, SQLite (logs/checkpoints/agent.sqlite) for real runs.

Usage
    python langgraph_pipeline.py --no-llm          # run to the attestation gate; write the review packet
    python langgraph_pipeline.py --resume <run_id> # after the attestation record exists: check it, write the report
"""

from __future__ import annotations

import argparse
import json
import operator
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone, date
from pathlib import Path
from typing import Annotated, Any, Callable, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

import signals

ROOT = Path(__file__).resolve().parent
RECIPE = "insider-signal-agent"
RECIPE_VERSION = "0.1.0"
PACKET_MARK = "NOT ATTESTED — NOT A REPORT"
EDGAR = "https://www.sec.gov/Archives/edgar/data"
NOTE_PREFIX = "Model judgment: "
NOTE_MAX_CHARS = 400
MODEL = "claude-opus-5-5"

# Hashes cleared at the logged gates (logs/RUN_LOG.md): G2 2026-11-05, G3 2026-11-20, Rule 12 and G4 2026-12-05.
GATE_HASHES = {
    "insider_buys.csv": "a7ec55298bf886c0090f7c5fc4e93bfb18faeabc5d4c407db8d77abefdb75b16",
    "enriched_buys.csv": "bd5fdf25b9df9bd584be2d6f5b1778e03d7656297dc4337dd3cc798b071aaafd",
    "fund_lookup.csv": signals.FUND_LOOKUP_SHA256,
    "clusters.json": "77aaf3c8dc05b3d9f1759ee9d549228cebf142602c7d2be36f10d0bd09d1e316",
}


@dataclass
class Paths:
    verified: Path = ROOT / "data" / "verified"
    prereg: Path = ROOT / "PRE_REGISTRATION.md"
    signals_py: Path = Path(signals.__file__)
    reports: Path = ROOT / "reports"
    logs: Path = ROOT / "logs"
    hashes: dict = field(default_factory=lambda: dict(GATE_HASHES))

    def v(self, name: str) -> Path:
        return self.verified / name

    @property
    def attestations(self) -> Path:
        return self.logs / "attestations"


class State(TypedDict, total=False):
    run_id: str
    run_date: str
    no_llm: bool
    gate_passed: bool
    gate_checks: list
    inputs: dict
    counts: dict
    t_strong: str
    t_strong_limitation: str
    clusters: list
    notes: dict
    packet_path: str
    attestation_path: str
    attested: bool
    attestation_problems: list
    report_path: str
    run_log: Annotated[list, operator.add]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _log(node: str, **kw) -> dict:
    return {"run_log": [{"ts": _now(), "node": node, **kw}]}


def filing_link(issuer_cik: str, accession: str) -> str:
    return f"{EDGAR}/{int(issuer_cik)}/{accession.replace('-', '')}/"


# ----------------------------------------------------------------------- gate

def _keys(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k, f"{path}.{k}"
            yield from _keys(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _keys(v, f"{path}[{i}]")


def gate_checks(p: Paths) -> list[dict]:
    """Every upstream condition this stage depends on. Each check: {check, passed, detail}."""
    out: list[dict] = []

    def add(name, ok, detail):
        out.append({"check": name, "passed": bool(ok), "detail": detail})

    def sha(name):
        f = p.v(name)
        return signals.sha256_file(f) if f.exists() else None

    def summary(name):
        f = p.v(name)
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}

    got = {n: sha(n) for n in p.hashes}
    conf, enr, fund = summary("conformance_summary.json"), summary("enrich_summary.json"), summary("fund_lookup_summary.json")
    add("G2: insider_buys.csv hash", got["insider_buys.csv"] == p.hashes["insider_buys.csv"] == conf.get("insider_buys_sha256"),
        "insider_buys.csv = G2-cleared hash = conformance_summary.json")
    add("G2: conformance promoted, no failed check", conf.get("promoted") is True and conf.get("failed_checks") == [],
        "conformance_summary.json")
    add("G3: enriched_buys.csv hash", got["enriched_buys.csv"] == p.hashes["enriched_buys.csv"] == enr.get("enriched_buys_sha256"),
        "enriched_buys.csv = G3-cleared hash = enrich_summary.json")
    add("G3: enrich promoted, no failed check", enr.get("promoted") is True and enr.get("failed_checks") == [],
        "enrich_summary.json (enrich.py --check not re-run: it recomputes returns)")
    add("Rule 12: fund_lookup.csv hash", got["fund_lookup.csv"] == p.hashes["fund_lookup.csv"] == fund.get("csv_sha256"),
        "fund_lookup.csv = Rule 12 hash = fund_lookup_summary.json")
    try:
        prereg = signals.check_prereg(p.prereg)
        add("G4: signals.py --check-prereg", all(r["ok"] for r in prereg),
            f"{sum(r['ok'] for r in prereg)} of {len(prereg)} registered values match")
    except Exception as err:                                  # an unreadable file is a failed check
        add("G4: signals.py --check-prereg", False, f"error: {err}")
    add("G4: clusters.json hash", got["clusters.json"] == p.hashes["clusters.json"], "clusters.json = G4-cleared hash")
    cj = summary("clusters.json")
    inputs = cj.get("inputs", {})
    add("G4: clusters.json built from the cleared inputs",
        inputs.get("enriched_buys.csv") == p.hashes["enriched_buys.csv"] and inputs.get("fund_lookup.csv") == p.hashes["fund_lookup.csv"]
        and inputs.get("PRE_REGISTRATION.md") is not None, "inputs recorded in clusters.json")
    add("G4: clusters.json built by the current signals.py",
        p.signals_py.exists() and cj.get("script_sha256") == signals.sha256_file(p.signals_py), "script_sha256")
    bad = [path for k, path in _keys(cj) if k != "returns_read" and signals.FORBIDDEN_COLUMN_RE.search(k)]
    add("G4: clusters.json holds no return", cj.get("returns_read") is False and not bad,
        "returns_read false; no return-like key" + (f" (found {bad[:3]})" if bad else ""))
    return out


def conformance_gate(state: State, p: Paths) -> dict:
    checks = gate_checks(p)
    passed = all(c["passed"] for c in checks)
    return {"gate_passed": passed, "gate_checks": checks,
            **_log("conformance_gate", passed=passed, failed=[c["check"] for c in checks if not c["passed"]])}


# ----------------------------------------------------------------------- clusters

def cluster_score(state: State, p: Paths) -> dict:
    cj = json.loads(p.v("clusters.json").read_text(encoding="utf-8"))
    keep = []
    for c in cj["clusters"]:
        if c["label"] not in ("STRONG", "WATCH"):
            continue
        members = [{**m, "after_signal": False} for m in c["members_at_signal"]] + \
                  [{**m, "after_signal": True} for m in c["members_after_signal"]]
        keep.append({
            "cluster_id": c["cluster_id"], "label": c["label"], "issuer_cik": c["issuer_cik"],
            "issuer_name": c["issuer_name"], "signal_date": c["signal_date"], "anchor_date": c["anchor_date"],
            "window_end": c["window_end"], "period": c["period"], "score": c["score"],
            "n_insiders": c["n_insiders"], "has_ceo_or_cfo": c["has_ceo_or_cfo"],
            "n_plan_or_unknown_buys": c["n_plan_or_unknown_buys"],
            "completing_accession": c["completing_accession"],
            "insiders": [{k: i[k] for k in ("owner_ciks", "role_weight", "is_ceo", "is_cfo", "size_factor")}
                         for i in c["insiders"]],
            "members": [{"accession": m["accession"], "filing_date": m["filing_date"], "owner_ciks": m["owner_ciks"],
                         "n_buys": len(m["buys"]), "after_signal": m["after_signal"],
                         "link": filing_link(c["issuer_cik"], m["accession"])} for m in members],
        })
    keep.sort(key=lambda c: (c["label"] != "STRONG", c["signal_date"], c["cluster_id"]))
    counts = {**cj["summary"], "funnel": cj["funnel"]["total"],
              "rule12_unknown_issuers": cj["funnel"]["rule12_unknown_issuers"]}
    return {"clusters": keep, "counts": counts, "t_strong": str(cj["t_strong"]),
            "t_strong_limitation": cj["t_strong_limitation"], "inputs": cj["inputs"],
            **_log("cluster_score", strong=sum(c["label"] == "STRONG" for c in keep),
                   watch=sum(c["label"] == "WATCH" for c in keep))}


# ----------------------------------------------------------------------- research notes

NoteFn = Callable[[dict], "str | None"]


def note_input(c: dict) -> dict:
    """The only fields a note may draw on: this cluster's fields in the state."""
    return {k: c[k] for k in ("label", "issuer_name", "signal_date", "n_insiders", "has_ceo_or_cfo",
                              "n_plan_or_unknown_buys", "insiders", "period")}


def valid_note(text: str | None) -> str | None:
    """Prefix with 'Model judgment:'; reject empty, over-long, or any text with a digit (no numbers added)."""
    if not text:
        return None
    t = " ".join(text.split())
    if t.lower().startswith("model judgment:"):
        t = t[len("model judgment:"):].strip()
    if not t or re.search(r"\d", t) or len(NOTE_PREFIX) + len(t) > NOTE_MAX_CHARS:
        return None
    return NOTE_PREFIX + t


def claude_note_fn() -> NoteFn:
    """One short Claude call per cluster. Not exercised by the tests or the --no-llm run."""
    import anthropic
    client = anthropic.Anthropic()
    system = ("You write one or two plain sentences about an SEC Form 4 insider-buying cluster for a human "
              "reviewer. Use only the JSON fields given. Do not write any digit or number, do not mention "
              "returns, prices or performance, and do not give investment advice.")

    def fn(fields: dict) -> str | None:
        r = client.beta.messages.create(
            model=MODEL, max_tokens=2048, output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            system=system, messages=[{"role": "user", "content": json.dumps(fields, sort_keys=True)}])
        if r.stop_reason == "refusal":
            return None
        return " ".join(b.text for b in r.content if b.type == "text")
    return fn


def research(state: State, p: Paths, note_fn: NoteFn | None) -> dict:
    if note_fn is None:
        try:
            note_fn = claude_note_fn()
        except Exception as err:      # no SDK or no credentials: no notes, not a halt
            return {"notes": {}, **_log("research", skipped=f"no model available: {type(err).__name__}")}
    notes, dropped = {}, 0
    for c in state["clusters"]:
        n = valid_note(note_fn(note_input(c)))
        if n:
            notes[c["cluster_id"]] = n
        else:
            dropped += 1
    return {"notes": notes, **_log("research", notes=len(notes), dropped=dropped)}


# ----------------------------------------------------------------------- packet, attestation, report

def _yn(b: bool) -> str:
    return "yes" if b else "no"


def _cluster_rows(clusters: list, notes: dict) -> list[str]:
    rows = ["| Cluster | Label | Issuer (CIK) | Signal date | Score | Insiders | CEO/CFO | 10b5-1 plan/unknown buys | Members (filing date · owner CIKs · link) |",
            "|---|---|---|---|---|---|---|---|---|"]
    for c in clusters:
        mem = "<br>".join(f"{'(after signal) ' if m['after_signal'] else ''}{m['filing_date']} · "
                          f"{', '.join(m['owner_ciks'])} · [{m['accession']}]({m['link']})" for m in c["members"])
        name = c["issuer_name"].replace("|", "/")
        rows.append(f"| {c['cluster_id']} | {c['label']} | {name} ({c['issuer_cik']}) | {c['signal_date']} | {c['score']} | "
                    f"{c['n_insiders']} | {_yn(c['has_ceo_or_cfo'])} | {c['n_plan_or_unknown_buys']} | {mem} |")
        if c["cluster_id"] in notes:
            rows.append(f"| | | *{notes[c['cluster_id']]}* | | | | | | |")
    return rows


def _counts_lines(s: State) -> list[str]:
    k = s["counts"]
    lines = ["| | Combined | 2023 Q2 – 2024 Q2 | 2024 Q3 – 2026 Q3 |", "|---|---|---|---|"]
    periods = ["combined", "2023q2-2024q2", "2024q3-2026q3"]
    for label, key, fmt in (("Eligible buys", "eligible_buys", "{:,}"), ("Clusters", "clusters", "{:,}"),
                            ("STRONG", "STRONG", "{:,}"), ("WATCH", "WATCH", "{:,}"), ("SKIP buys", "SKIP_buys", "{:,}"),
                            ("Skip rate over eligible buys", "skip_rate_of_eligible", "{:.2%}"),
                            ("Skip rate over all verified buys", "skip_rate_of_verified", "{:.2%}")):
        lines.append(f"| {label} | " + " | ".join(fmt.format(k[p][key]) for p in periods) + " |")
    return lines


def attestation_path(p: Paths, run_id: str) -> Path:
    """One attestation record per run: logs/attestations/insider-signal-agent-<run_id>.md."""
    return p.attestations / f"{RECIPE}-{run_id}.md"


def review_packet(state: State, p: Paths) -> dict:
    p.reports.mkdir(parents=True, exist_ok=True)
    path = p.reports / f"review_packet_{state['run_id']}.md"
    att = attestation_path(p, state["run_id"])
    notes = state.get("notes") or {}
    strong = [c for c in state["clusters"] if c["label"] == "STRONG"]
    watch = [c for c in state["clusters"] if c["label"] == "WATCH"]
    lines = [
        f"# {PACKET_MARK}", "",
        f"**Review packet — {RECIPE} v{RECIPE_VERSION}** · run `{state['run_id']}` · {state['run_date']}", "",
        f"> {PACKET_MARK}. This packet lists clusters, labels, members and filing links for review. It contains no "
        "returns and is not a signal report. A report is written only after a self-attestation (G6 reviewer: "
        f"Gomathy S., external review pending) is recorded at `{att.relative_to(p.logs.parent) if att.is_relative_to(p.logs.parent) else att}` "
        "naming this run id.", "",
        "## Gate checks", "", "| Check | Result | Detail |", "|---|---|---|",
        *[f"| {c['check']} | {'PASS' if c['passed'] else 'FAIL'} | {c['detail']} |" for c in state["gate_checks"]], "",
        "## Inputs", "", *[f"- `{k}` SHA-256 `{v}`" for k, v in sorted(state["inputs"].items())], "",
        "## Counts (SIGNALS, PRE_REGISTRATION Rule 13)", "", *_counts_lines(state), "",
        f"- T_strong = **{state['t_strong']}**. Limitation: {state['t_strong_limitation']}.",
        f"- Rule 12 unknown-fund issuers excluded: {state['counts']['rule12_unknown_issuers']}.",
        f"- Research notes: {'none (--no-llm)' if state.get('no_llm') else f'{len(notes)}, each labeled model judgment'}.", "",
        f"## STRONG clusters ({len(strong)})", "", *_cluster_rows(strong, notes), "",
        f"## WATCH clusters ({len(watch)})", "", *_cluster_rows(watch, notes), "",
        "## Attestation required before any report", "",
        f"Record `{att.name}` in `logs/attestations/` in the SNICKERDOODLE format (`## Attestation`, a `### Tested` "
        "table with Ran / Saw / Expected rows including one deliberate attempt to break it, `### Did not test`, "
        f"`### Broke during testing, fixed`), naming run `{state['run_id']}` and stating that it is a "
        "self-attestation. Then run `python langgraph_pipeline.py --resume " + state["run_id"] + "`.", "",
        f"# {PACKET_MARK}", "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    out = {"packet_path": str(path), **_log("review_packet", path=str(path.name), strong=len(strong), watch=len(watch))}
    write_run_json(p, {**state, **out, "run_log": state.get("run_log", []) + out["run_log"]})
    return out


def check_attestation(path: Path, run_id: str) -> list[str]:
    """Problems with an attestation record (empty = acceptable). Checks form only; the human judges content."""
    if not path.exists():
        return [f"no attestation record at {path.name}"]
    t = path.read_text(encoding="utf-8")
    probs = []
    if run_id not in t:
        probs.append(f"does not name run {run_id}")
    if not re.search(r"self[- ]attestation", t, re.I):
        probs.append("does not state it is a self-attestation")
    if not re.search(rf"^- Recipe: {re.escape(RECIPE)} v\S+", t, re.M):
        probs.append("missing '- Recipe: insider-signal-agent v<version>'")
    if not re.search(r"^- By: \S.*·", t, re.M):
        probs.append("missing '- By: <name> · <date>'")
    for h in ("## Attestation", "### Tested", "### Did not test", "### Broke during testing, fixed"):
        if not re.search(rf"^{re.escape(h)}\s*$", t, re.M):
            probs.append(f"missing section '{h}'")
    tested = re.search(r"^### Tested\s*$(.*?)(?=^### |\Z)", t, re.M | re.S)
    rows = [l for l in (tested.group(1).splitlines() if tested else []) if l.strip().startswith("|")]
    if len(rows) < 3 or not re.match(r"^\|\s*Ran\s*\|\s*Saw\s*\|\s*Expected\s*\|", rows[0]):
        probs.append("'### Tested' needs a Ran | Saw | Expected table with at least one row")
    dnt = re.search(r"^### Did not test\s*$(.*?)(?=^### |\Z)", t, re.M | re.S)
    if not dnt or not re.search(r"^\s*-\s+\S", dnt.group(1), re.M):
        probs.append("'### Did not test' is empty")
    return probs


def attestation_gate(state: State, p: Paths) -> dict:
    att = attestation_path(p, state["run_id"])
    interrupt({"run_id": state["run_id"], "packet": state["packet_path"], "attestation_required": str(att)})
    probs = check_attestation(att, state["run_id"])
    return {"attested": not probs, "attestation_path": str(att), "attestation_problems": probs,
            **_log("attestation_gate", attested=not probs, problems=probs)}


def report(state: State, p: Paths) -> dict:
    att = Path(state["attestation_path"])
    probs = check_attestation(att, state["run_id"])      # never trust the routing alone
    if probs:
        return {"attested": False, "attestation_problems": probs, **_log("report", refused=probs)}
    dnt = re.search(r"^### Did not test\s*$(.*?)(?=^### |\Z)", att.read_text(encoding="utf-8"), re.M | re.S).group(1).strip()
    notes = state.get("notes") or {}
    path = p.reports / f"signal_report_{state['run_id']}.md"
    lines = [
        f"# Signal report — {RECIPE} v{RECIPE_VERSION}", "",
        f"- Run `{state['run_id']}` · {state['run_date']}",
        f"- **Self-attested** by the G6 reviewer during development (external review pending): `{att.name}`",
        *[f"- `{k}` SHA-256 `{v}`" for k, v in sorted(state["inputs"].items())],
        "- This report contains no returns; the Rule 14 backtest reports them separately.", "",
        "## Funnel", "", *_counts_lines(state), "",
        f"T_strong = {state['t_strong']} ({state['t_strong_limitation']}).", "",
        "## Signals", "", *_cluster_rows(state["clusters"], notes), "",
        "## Model notes", "",
        *(["Notes are model judgment, built only from each cluster's fields."] if notes else ["None."]), "",
        "## Limits (from the attestation's Did not test)", "", dnt, "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    out = {"report_path": str(path), **_log("report", path=path.name)}
    write_run_json(p, {**state, **out, "run_log": state.get("run_log", []) + out["run_log"]})
    return out


def write_run_json(p: Paths, state: dict) -> None:
    p.logs.mkdir(parents=True, exist_ok=True)
    slim = {k: v for k, v in state.items() if k != "clusters"}
    slim["n_clusters_in_state"] = len(state.get("clusters") or [])
    (p.logs / f"run_{state['run_id']}.json").write_text(json.dumps(slim, indent=1, sort_keys=True) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------- graph

def build_graph(p: Paths, checkpointer, note_fn: NoteFn | None = None):
    g = StateGraph(State)
    g.add_node("conformance_gate", lambda s: conformance_gate(s, p))
    g.add_node("cluster_score", lambda s: cluster_score(s, p))
    g.add_node("research", lambda s: research(s, p, note_fn))
    g.add_node("review_packet", lambda s: review_packet(s, p))
    g.add_node("attestation_gate", lambda s: attestation_gate(s, p))
    g.add_node("report", lambda s: report(s, p))
    g.add_edge(START, "conformance_gate")
    g.add_conditional_edges("conformance_gate", lambda s: "cluster_score" if s["gate_passed"] else END)
    g.add_conditional_edges("cluster_score",
                            lambda s: "research" if (not s.get("no_llm") and s["clusters"]) else "review_packet")
    g.add_edge("research", "review_packet")
    g.add_edge("review_packet", "attestation_gate")
    g.add_conditional_edges("attestation_gate", lambda s: "report" if s["attested"] else END)
    g.add_edge("report", END)
    return g.compile(checkpointer=checkpointer)


def make_checkpointer(kind: str, path: Path | None = None):
    """TODO 10: 'memory' for tests, 'sqlite' for real runs (survives between the run and --resume)."""
    if kind == "memory":
        return InMemorySaver()
    from langgraph.checkpoint.sqlite import SqliteSaver
    path.parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(str(path), check_same_thread=False))


def new_run_id(now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    return f"isa-{now.strftime('%Y%m%dT%H%M%SZ')}"


def start(graph, run_id: str, run_date: str, no_llm: bool) -> dict:
    return graph.invoke({"run_id": run_id, "run_date": run_date, "no_llm": no_llm, "run_log": []},
                        {"configurable": {"thread_id": run_id}})


def resume(graph, run_id: str) -> dict:
    return graph.invoke(Command(resume={"resumed_at": _now()}), {"configurable": {"thread_id": run_id}})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="AGENT stage: gates, clusters, review packet, attestation, report.")
    ap.add_argument("--no-llm", action="store_true", help="skip the research node (no model notes)")
    ap.add_argument("--resume", metavar="RUN_ID", help="resume a run at the attestation gate")
    ap.add_argument("--checkpoint-db", type=Path, default=ROOT / "logs" / "checkpoints" / "agent.sqlite")
    args = ap.parse_args(argv)
    p = Paths()
    graph = build_graph(p, make_checkpointer("sqlite", args.checkpoint_db))
    if args.resume:
        out = resume(graph, args.resume)
        if out.get("report_path"):
            print(f"agent: attested; report {Path(out['report_path']).name}")
            return 0
        print("agent: NOT attested; no report. " + "; ".join(out.get("attestation_problems") or []))
        return 2
    run_id = new_run_id()
    out = start(graph, run_id, date.today().isoformat(), args.no_llm)
    if not out.get("gate_passed"):
        for c in out.get("gate_checks", []):
            if not c["passed"]:
                print(f"FAIL  {c['check']}: {c['detail']}", file=sys.stderr)
        print(f"agent: run {run_id} stopped at the conformance gate; nothing written", file=sys.stderr)
        return 1
    print(f"agent: run {run_id} paused at the attestation gate · packet {Path(out['packet_path']).name} · "
          f"needs logs/attestations/{attestation_path(p, run_id).name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
