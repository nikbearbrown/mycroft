"""Score system guidance items against the reference labels, and write docs/results.md.

    python -m ecis.eval.score                 # print the results table
    python -m ecis.eval.score --write         # also write docs/results.md

Match levels (one-to-one within a document, closest values first):
  headline : same document, same normalised metric, same period, low and high within 0.5%
  strict   : headline + same basis + same unit family
  lenient  : same document, same period, low and high within 0.5% (metric ignored)
  value    : same document, low and high within 0.5% (used for field-level accuracy)

Confidence intervals: 2,000 bootstrap resamples of companies (the split is by company).
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from typing import Any, Callable

REPO = Path(__file__).resolve().parents[3]
TAG = "v1-frozen"            # the clean held-out run; v1.1 is scored next to it when present
TAGS = ("v1-frozen", "v1.1")
EVAL_DIR = REPO / "data" / "eval" / TAG
RESULTS_MD = REPO / "docs" / "results.md"
TOL = 0.005
N_BOOT = 2000
SEED = 20261119
TUNED_ON = {"NVDA", "CRM"}

_SCALE = {"USD trillion": 1e12, "USD billion": 1e9, "USD million": 1e6, "USD thousand": 1e3, "USD": 1.0,
          "shares million": 1e6, "shares": 1.0}
_METRIC_ALIASES = {"sales": "revenue", "net_sales": "revenue", "opex": "operating_expenses", "diluted_eps": "eps",
                   "fcf": "free_cash_flow", "free_cash_flow_conversion": "free_cash_flow"}


# ------------------------------------------------------------------ loading

def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []


def norm_metric(m: str | None) -> str:
    m = (m or "other").strip().lower().replace(" ", "_")
    return _METRIC_ALIASES.get(m, m)


def unit_family(u: str | None) -> str:
    u = u or ""
    return "USD" if u.startswith("USD") else ("shares" if u.startswith("shares") else u)


def base(v: float | None, unit: str | None) -> float | None:
    return None if v is None else v * _SCALE.get(unit or "", 1.0)


def close(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return False
    if a == b:
        return True
    return abs(a - b) <= TOL * max(abs(a), abs(b))


def _item(doc_id, metric, basis, period, low, high, unit, **extra) -> dict[str, Any]:
    return {"doc_id": doc_id, "metric": norm_metric(metric), "basis": basis or "unspecified", "period": period,
            "low": low, "high": high, "unit": unit, "ufam": unit_family(unit),
            "blow": base(low, unit), "bhigh": base(high, unit), **extra}


def load_reference_items(doc_ids: set[str]) -> tuple[list[dict], list[dict]]:
    """Accepted level items (deduplicated within a document) and rejected ones."""
    from ecis.eval.reference_labels import load_reference

    acc, rej, seen = [], [], set()
    for r in load_reference():
        if r.get("record") != "item" or r["doc_id"] not in doc_ids:
            continue
        it = r["item"]
        if it.get("kind") == "delta" or it.get("low") is None:
            continue
        x = _item(r["doc_id"], it.get("metric"), it.get("basis"), it.get("period"), it.get("low"), it.get("high"),
                  it.get("unit"), ref_id=r["ref_id"], direction=r.get("direction"), quote=it.get("quote", ""),
                  quote_start=it.get("quote_start"))
        if r["status"] != "accepted":
            rej.append(x)
            continue
        key = (x["doc_id"], x["metric"], x["period"], x["ufam"], round(x["blow"] or 0, 6), round(x["bhigh"] or 0, 6))
        if key in seen:
            continue
        seen.add(key)
        acc.append(x)
    return acc, rej


def load_system_items(doc_ids: set[str], split: str) -> list[dict]:
    out, seen = [], set()
    for r in load_jsonl(EVAL_DIR / f"system_items_{split}.jsonl"):
        if r["doc_id"] not in doc_ids or r.get("low") is None:
            continue
        x = _item(r["doc_id"], r["metric"], r["basis"], r["period"], r["low"], r["high"], r["unit"],
                  signal_id=r["signal_id"], direction=r["direction"], confidence=r.get("confidence") or 0.0,
                  quote=r.get("quote", ""))
        key = (x["doc_id"], x["metric"], x["basis"], x["period"], x["ufam"], round(x["blow"] or 0, 6), round(x["bhigh"] or 0, 6))
        if key in seen:              # same item twice in one document (sentence + table row) counts once
            continue
        seen.add(key)
        out.append(x)
    return out


# ------------------------------------------------------------------ matching

def _values_close(s: dict, r: dict) -> bool:
    return s["ufam"] == r["ufam"] and close(s["blow"], r["blow"]) and close(s["bhigh"], r["bhigh"])


LEVELS: dict[str, Callable[[dict, dict], bool]] = {
    "headline": lambda s, r: s["metric"] == r["metric"] and s["period"] == r["period"] and _values_close(s, r),
    "strict": lambda s, r: (s["metric"] == r["metric"] and s["period"] == r["period"] and _values_close(s, r)
                            and s["basis"] == r["basis"]),
    "lenient": lambda s, r: s["period"] == r["period"] and _values_close(s, r),
    "value": lambda s, r: _values_close(s, r),
}


def match(system: list[dict], reference: list[dict], level: str) -> list[tuple[dict, dict]]:
    """One-to-one greedy matching within each document, closest values first."""
    ok = LEVELS[level]
    pairs = []
    by_doc_r: dict[str, list[dict]] = defaultdict(list)
    for r in reference:
        by_doc_r[r["doc_id"]].append(r)
    for doc, refs in by_doc_r.items():
        sys_d = [s for s in system if s["doc_id"] == doc]
        cands = []
        for i, s in enumerate(sys_d):
            for j, r in enumerate(refs):
                if ok(s, r):
                    d = abs((s["blow"] or 0) - (r["blow"] or 0)) + abs((s["bhigh"] or 0) - (r["bhigh"] or 0))
                    cands.append((d, i, j))
        used_s, used_r = set(), set()
        for _, i, j in sorted(cands):
            if i not in used_s and j not in used_r:
                used_s.add(i), used_r.add(j)
                pairs.append((sys_d[i], refs[j]))
    return pairs


def prf(n_match: int, n_sys: int, n_ref: int) -> dict[str, float | None]:
    p = n_match / n_sys if n_sys else None
    r = n_match / n_ref if n_ref else None
    f = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
    return {"precision": p, "recall": r, "f1": f}


def bootstrap(system: list[dict], reference: list[dict], level: str, companies: dict[str, str]) -> dict[str, Any]:
    """Point estimates and company-level bootstrap 95% intervals."""
    pairs = match(system, reference, level)
    per_company: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for s in system:
        per_company[companies[s["doc_id"]]][1] += 1
    for r in reference:
        per_company[companies[r["doc_id"]]][2] += 1
    for s, _ in pairs:
        per_company[companies[s["doc_id"]]][0] += 1
    names = sorted(set(companies.values()))
    point = prf(len(pairs), len(system), len(reference))
    rng = random.Random(SEED)
    samples = defaultdict(list)
    for _ in range(N_BOOT):
        pick = [rng.choice(names) for _ in names]
        m = sum(per_company[c][0] for c in pick)
        ns = sum(per_company[c][1] for c in pick)
        nr = sum(per_company[c][2] for c in pick)
        for k, v in prf(m, ns, nr).items():
            if v is not None:
                samples[k].append(v)
    ci = {k: (round(_pct(v, 2.5), 3), round(_pct(v, 97.5), 3)) for k, v in samples.items()}
    return {"level": level, "matched": len(pairs), "n_system": len(system), "n_reference": len(reference),
            "n_companies": len(names), **{k: (round(v, 3) if v is not None else None) for k, v in point.items()}, "ci95": ci}


def _pct(values: list[float], q: float) -> float:
    s = sorted(values)
    if not s:
        return float("nan")
    k = (len(s) - 1) * q / 100
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


# ------------------------------------------------------------------ direction and fields

def direction_accuracy(pairs: list[tuple[dict, dict]]) -> dict[str, Any]:
    usable = [(s, r) for s, r in pairs if r.get("direction") in ("raised", "lowered", "maintained", "initiated")]
    correct = sum(1 for s, r in usable if s["direction"] == r["direction"])
    conf = Counter((r["direction"], s["direction"]) for s, r in usable)
    return {"n": len(usable), "correct": correct, "accuracy": round(correct / len(usable), 3) if usable else None,
            "excluded_reference_unknown": len(pairs) - len(usable),
            "confusion_reference_to_system": {f"{a}→{b}": n for (a, b), n in sorted(conf.items())}}


def field_accuracy(pairs: list[tuple[dict, dict]]) -> dict[str, Any]:
    out = {"n": len(pairs)}
    for f in ("metric", "period", "basis", "ufam"):
        k = sum(1 for s, r in pairs if s[f] == r[f])
        out["unit" if f == "ufam" else f] = round(k / len(pairs), 3) if pairs else None
    return out


# ------------------------------------------------------------------ errors

def categorise_false_positive(s: dict, reference: list[dict], rejected: list[dict], matched_refs: set[int]) -> str:
    refs = [r for r in reference if r["doc_id"] == s["doc_id"]]
    if any(_values_close(s, r) and s["period"] == r["period"] for r in refs):
        return "metric differs from reference" if not any(id(r) in matched_refs and _values_close(s, r) and s["metric"] == r["metric"]
                                                          for r in refs) else "duplicate of a matched item"
    if any(_values_close(s, r) and s["metric"] == r["metric"] for r in refs):
        return "period differs from reference"
    if any(_values_close(s, r) for r in refs):
        return "metric and period differ"
    if any(s["metric"] == r["metric"] and s["period"] == r["period"] for r in refs):
        return "same metric+period, different values"
    if any(r["doc_id"] == s["doc_id"] and _values_close(s, r) for r in rejected):
        return "matches a reference item rejected by the checks"
    return "no reference counterpart"


def chunk_categories(doc: dict) -> dict[str, Any]:
    """Recompute the pipeline's chunks for a document (deterministic, no LLM) and read the
    routing category of each chunk from the eval checkpoints."""
    from ecis.config.features import source_from_path
    from ecis.preprocessing.chunk_validator import filter_chunks
    from ecis.preprocessing.chunker import _parse_sections, chunk_text
    from ecis.preprocessing.cleaner import clean_file
    from ecis.preprocessing.normaliser import normalise_transcript

    path = REPO / doc["raw_path"]
    text = normalise_transcript(clean_file(path), source=source_from_path(path, doc["ticker"]))
    chunks = []
    for sec in _parse_sections(text):
        for t, a, b in chunk_text(sec["text"]):
            chunks.append({"chunk_index": len(chunks), "text": t, "section_label": sec["section_label"]})
    accepted, _ = filter_chunks(chunks)
    for i, c in enumerate(accepted):
        c["chunk_index"] = i
    conn = sqlite3.connect(EVAL_DIR / doc["split"] / "db" / "checkpoints.db")
    row = conn.execute("SELECT state_json FROM checkpoints WHERE node_id='escalation' AND graph_id LIKE ? ORDER BY checkpoint_id DESC LIMIT 1",
                       (f"{doc['ticker'].upper()}|{path.resolve()}|%",)).fetchone()
    conn.close()
    cats = {}
    if row:
        st = json.loads(row[0])
        for k in "abcd":
            for idx in st.get(f"category_{k}_indices", []):
                cats[idx] = k.upper()
    return {"chunks": accepted, "categories": cats}


def categorise_miss(r: dict, system: list[dict], chunk_info: dict[str, dict]) -> str:
    sys_d = [s for s in system if s["doc_id"] == r["doc_id"]]
    if not sys_d and system:
        return "document produced no system items"
    if any(_values_close(s, r) and s["period"] == r["period"] for s in sys_d):
        return "found with a different metric"
    if any(_values_close(s, r) and s["metric"] == r["metric"] for s in sys_d):
        return "found with a different period"
    if any(_values_close(s, r) for s in sys_d):
        return "found with different metric and period"
    if any(s["metric"] == r["metric"] and s["period"] == r["period"] for s in sys_d):
        return "same metric+period, different values"
    info = chunk_info.get(r["doc_id"])
    if info:
        q = (r.get("quote") or "")[:60]
        hits = [c["chunk_index"] for c in info["chunks"] if q and q in c["text"]]
        if hits and all(info["categories"].get(i) == "D" for i in hits):
            return "chunk not routed to the LLM"
        if hits:
            return "routed to the LLM, no matching item extracted"
        return "quote not located in a single chunk"
    return "routed to the LLM, no matching item extracted"


# ------------------------------------------------------------------ operations

def operations(split: str, docs: list[dict]) -> dict[str, Any]:
    runs = [r for r in load_jsonl(EVAL_DIR / "runs.jsonl") if r["split"] == split]
    last = {}
    for r in runs:
        last[r["doc_id"]] = r                  # latest run per document
    runs = [last[d["doc_id"]] for d in docs if d["doc_id"] in last]
    if not runs:
        return {}
    conn = sqlite3.connect(EVAL_DIR / split / "db" / "agents.db")
    per = []
    for r in runs:
        row = conn.execute("""SELECT COUNT(*), COALESCE(SUM(prompt_tokens),0), COALESCE(SUM(completion_tokens),0),
                                     COALESCE(SUM(cost_usd),0), COALESCE(SUM(status='error'),0)
                              FROM llm_calls WHERE called_at >= ? AND called_at <= ? AND purpose != 'health_check'""",
                           (r["start"], r["end"])).fetchone()
        per.append({"doc_id": r["doc_id"], "seconds": r["seconds"], "calls": row[0], "in": row[1], "out": row[2],
                    "usd": row[3], "errors": row[4], "error": r.get("error")})
    lat = sorted(x[0] for x in conn.execute("SELECT latency_ms FROM llm_calls WHERE purpose != 'health_check'"))
    conn.close()
    secs = sorted(p["seconds"] for p in per)

    def q(v, p):
        return round(_pct(v, p), 1) if v else None
    return {"filings": len(per), "failed_runs": sum(1 for p in per if p["error"]),
            "llm_calls_per_filing_mean": round(sum(p["calls"] for p in per) / len(per), 1),
            "llm_calls_per_filing_median": median(p["calls"] for p in per),
            "tokens_in_per_filing_mean": round(sum(p["in"] for p in per) / len(per)),
            "tokens_out_per_filing_mean": round(sum(p["out"] for p in per) / len(per)),
            "cost_per_filing_mean_usd": round(sum(p["usd"] for p in per) / len(per), 5),
            "cost_total_usd": round(sum(p["usd"] for p in per), 4),
            "latency_per_filing_p50_s": q(secs, 50), "latency_per_filing_p95_s": q(secs, 95),
            "llm_call_latency_p50_s": q([x / 1000 for x in lat], 50), "llm_call_latency_p95_s": q([x / 1000 for x in lat], 95),
            "llm_errors": sum(p["errors"] for p in per)}


# ------------------------------------------------------------------ evaluation

def set_tag(tag: str) -> None:
    """Point the loaders at one run's workspace (data/eval/<tag>/)."""
    global EVAL_DIR
    EVAL_DIR = REPO / "data" / "eval" / tag


def has_run(tag: str, split: str) -> bool:
    return any(r["split"] == split for r in load_jsonl(REPO / "data" / "eval" / tag / "runs.jsonl"))


def evaluate(split: str, with_errors: bool = True, tag: str = TAG) -> dict[str, Any]:
    from ecis.eval.labels import load_manifest

    set_tag(tag)

    docs = [m for m in load_manifest() if m["split"] == split]
    ids = {d["doc_id"] for d in docs}
    companies = {d["doc_id"]: d["ticker"] for d in docs}
    reference, rejected = load_reference_items(ids)
    system = load_system_items(ids, split)
    run_docs = {r["doc_id"] for r in load_jsonl(EVAL_DIR / "runs.jsonl")}
    out: dict[str, Any] = {"tag": tag, "split": split, "documents": len(docs), "documents_run": len(ids & run_docs),
                           "companies": len(set(companies.values()))}
    for level in ("headline", "strict", "lenient"):
        out[level] = bootstrap(system, reference, level, companies)
    headline_pairs = match(system, reference, "headline")
    out["direction"] = direction_accuracy(headline_pairs)
    out["fields_on_value_matches"] = field_accuracy(match(system, reference, "value"))
    out["operations"] = operations(split, docs)
    if split == "dev":
        tuned = {d for d, c in companies.items() if c in TUNED_ON}
        out["dev_excluding_nvda_crm"] = bootstrap([s for s in system if s["doc_id"] not in tuned],
                                                  [r for r in reference if r["doc_id"] not in tuned], "headline",
                                                  {d: c for d, c in companies.items() if d not in tuned})
    if with_errors:
        matched_s = {id(s) for s, _ in headline_pairs}
        matched_r = {id(r) for _, r in headline_pairs}
        fps = sorted([s for s in system if id(s) not in matched_s], key=lambda s: -s["confidence"])
        fp_cats = [(s, categorise_false_positive(s, reference, rejected, matched_r)) for s in fps]
        misses = [r for r in reference if id(r) not in matched_r]
        info = {d["doc_id"]: chunk_categories(d) for d in docs if d["doc_id"] in {r["doc_id"] for r in misses}}
        miss_cats = [(r, categorise_miss(r, system, info)) for r in misses]
        rng = random.Random(SEED)
        miss_top = rng.sample(miss_cats, min(20, len(miss_cats)))
        out["errors"] = {
            "false_positives": len(fps), "misses": len(misses),
            "fp_categories_all": dict(Counter(c for _, c in fp_cats).most_common()),
            "fp_categories_top20": dict(Counter(c for _, c in fp_cats[:20]).most_common()),
            "miss_categories_all": dict(Counter(c for _, c in miss_cats).most_common()),
            "miss_categories_sample20": dict(Counter(c for _, c in miss_top).most_common()),
            "fp_examples": _examples(fp_cats[:20], companies),
            "miss_examples": _examples(miss_top, companies),
        }
    return out


def _examples(rows: list[tuple[dict, str]], companies: dict[str, str]) -> dict[str, dict]:
    ex = {}
    for x, cat in rows:
        if cat not in ex:
            rng = f"{x['low']:g}" + (f"–{x['high']:g}" if x["high"] != x["low"] else "")
            ex[cat] = {"company": companies[x["doc_id"]], "doc_id": x["doc_id"], "metric": x["metric"], "basis": x["basis"],
                       "period": x["period"], "value": f"{rng} {x['unit']}", "quote": (x.get("quote") or "")[:220]}
    return ex


def reference_adjustment(test: dict[str, Any]) -> dict[str, Any]:
    """What the verified agreement and miss rates imply for the raw test numbers.

    Primary agreement figure: labels confirmed fully correct over all sampled labels
    (55/60 — "not sure" answers count as not confirmed). Secondary: over decided labels only.
    """
    from ecis.eval.verification import summarize, wilson

    v = summarize()
    lc = v["label_correct"]
    n_all = lc["decided"] + lc["with_any_unsure"]
    primary = {"correct": lc["correct"], "n": n_all, "rate": round(lc["correct"] / n_all, 3) if n_all else None,
               "ci95": tuple(round(x, 3) for x in wilson(lc["correct"], n_all))}
    decided = {"correct": lc["correct"], "n": lc["decided"], "rate": lc["rate"], "ci95": tuple(lc["ci95"])}
    miss_rate, miss_hi = v["missed_rate"]["miss_rate"], v["missed_rate"]["ci95"][1]
    h = test["headline"]
    n_ref, n_sys, m = h["n_reference"], h["n_system"], h["matched"]

    def recall_bound(agree: float | None) -> float | None:
        # If only a share `agree` of reference items is real guidance, the rest are not true
        # misses: recall rises to at most m / (n_ref * agree).
        return round(min(1.0, m / (n_ref * agree)), 3) if n_ref and agree else None
    errs = test.get("errors", {}).get("fp_categories_all", {})
    unref = errs.get("no reference counterpart", 0) + errs.get("matches a reference item rejected by the checks", 0)
    return {"primary": primary, "decided_only": decided,
            "recall_upper_primary_point": recall_bound(primary["rate"]),
            "recall_upper_primary_lower_ci": recall_bound(primary["ci95"][0]),
            "recall_upper_decided_lower_ci": recall_bound(decided["ci95"][0]),
            "miss_rate": miss_rate, "miss_rate_ci95": tuple(v["missed_rate"]["ci95"]),
            "fps_without_reference_counterpart": unref,
            "precision_upper_if_all_unreferenced_fps_are_real":
                round((m + unref) / n_sys, 3) if n_sys else None}


# ------------------------------------------------------------------ report

def _f(x, nd=3):
    return "—" if x is None else f"{x:.{nd}f}"


def _ci(d, k):
    c = d["ci95"].get(k)
    return "" if not c else f" ({c[0]:.2f}–{c[1]:.2f})"


LABEL = {("v1-frozen", "test"): "test, v1 — clean held-out (never tuned on)",
         ("v1.1", "test"): "test, v1.1 — after error diagnosis on test",
         ("v1-frozen", "dev"): "dev, v1 (tuned on)",
         ("v1.1", "dev"): "dev, v1.1 (tuned on)"}


def _row(label: str, d: dict | None) -> str:
    if d is None:
        return f"| {label} | not run | — | — | — |"
    return (f"| {label} | {d['n_system']} / {d['n_reference']} / {d['matched']} | {_f(d['precision'])}{_ci(d, 'precision')} | "
            f"{_f(d['recall'])}{_ci(d, 'recall')} | {_f(d['f1'])}{_ci(d, 'f1')} |")


def _error_tables(t: dict) -> list[str]:
    e = t["errors"]
    L = [f"{e['false_positives']} false positives and {e['misses']} misses at the headline level.", "",
         "**Top 20 false positives** (highest system confidence):", "",
         "| Category | Top 20 | All FPs | Example |", "| --- | --- | --- | --- |"]
    for cat, n in e["fp_categories_all"].items():
        ex = e["fp_examples"].get(cat)
        exs = f"{ex['company']}: {ex['metric']} {ex['period']} {ex['value']} — “{ex['quote'][:140]}”" if ex else ""
        L.append(f"| {cat} | {e['fp_categories_top20'].get(cat, 0)} | {n} | {exs} |")
    L += ["", "**20 misses** (seeded random sample of reference items the system did not match):", "",
          "| Category | Sample of 20 | All misses | Example |", "| --- | --- | --- | --- |"]
    for cat, n in e["miss_categories_all"].items():
        ex = e["miss_examples"].get(cat)
        exs = f"{ex['company']}: {ex['metric']} {ex['period']} {ex['value']} — “{ex['quote'][:140]}”" if ex else ""
        L.append(f"| {cat} | {e['miss_categories_sample20'].get(cat, 0)} | {n} | {exs} |")
    return L


# The 9 test documents that produced zero items under v1 (audit T1–T3). Used only to split
# the v1 → v1.1 change in the report; extraction never sees this list.
DIAGNOSED = ("GE_2026-07-16", "GE_2026-10-20", "HD_2026-11-17", "JNJ_2026-07-15", "JNJ_2026-10-13",
             "LULU_2026-06-04", "LULU_2026-09-03", "TMUS_2026-07-23", "TMUS_2026-10-28")


def subset_change() -> list[dict[str, Any]]:
    """Headline counts on the 9 diagnosed test documents vs the other 29, per version."""
    from ecis.eval.labels import load_manifest

    ids = {m["doc_id"] for m in load_manifest() if m["split"] == "test"}
    ref, _ = load_reference_items(ids)
    out = []
    for tag in TAGS:
        if not has_run(tag, "test"):
            continue
        set_tag(tag)
        sys_ = load_system_items(ids, "test")
        for name, keep in (("9 diagnosed documents", lambda d: d.startswith(DIAGNOSED)),
                           ("other 29 documents", lambda d: not d.startswith(DIAGNOSED))):
            s = [x for x in sys_ if keep(x["doc_id"])]
            r = [x for x in ref if keep(x["doc_id"])]
            m = len(match(s, r, "headline"))
            out.append({"tag": tag, "subset": name, "n_system": len(s), "n_reference": len(r), "matched": m,
                        "false_positives": len(s) - m, **{k: (round(v, 3) if v is not None else None)
                                                         for k, v in prf(m, len(s), len(r)).items()}})
    set_tag(TAG)
    return out


def render(R: dict[str, dict[str, dict | None]], adj: dict, meta: dict[str, dict], subsets: list | None = None) -> str:
    """R[tag][split] → markdown. v1 test is the headline number; v1.1 sits next to it."""
    test, dev = R["v1-frozen"]["test"], R["v1-frozen"]["dev"]
    t11, d11 = R.get("v1.1", {}).get("test"), R.get("v1.1", {}).get("dev")

    def code_line(tag):
        m = meta.get(tag) or {}
        if not m:
            return f"- `{tag}`: not run."
        return (f"- `{tag}`: code `{m.get('git_describe', '?')}` ({m.get('git_head', '?')[:12]}), model `{m.get('model', '?')}`; "
                f"extraction files changed since `v1-frozen`: {m.get('extraction_diff_vs_v1_frozen', '?').splitlines()[-1].strip()}.")

    L = ["# Results — ECIS guidance extraction on the gold set", "",
         "Reproduce: `make eval` (runs the pipeline on test and dev in an isolated workspace per version and split, then "
         "scores) or `make score` (scoring only, no LLM calls). Generated by `python -m ecis.eval.score --write`.", "",
         code_line("v1-frozen"), code_line("v1.1"),
         "- Reference: DeepSeek-V4-Pro labels (ref-v1 / ref-v2), accepted items only, human-verified on a 60-label sample "
         "(see `docs/eval/dataset.md`). The same reference scores both versions.",
         f"- Test: {test['documents']} documents, {test['companies']} companies. Dev: {dev['documents']} documents, "
         f"{dev['companies']} companies (the v1 fix rounds used NVDA and CRM exhibits; the other 8 were not used for tuning).",
         "- **v1 test is the clean held-out number.** v1.1 fixes (audit T1–T3) came from diagnosing why 9 *test* documents "
         "produced no items, so v1.1 test is reported as **after error diagnosis on test** — it is not a held-out estimate. "
         "The fixes are general rules and were measured on dev first.", "",
         "## Headline table", "",
         "Counts are system items / reference items / matched. 95% intervals from 2,000 company-level bootstrap resamples.", "",
         "| Run and match level | Sys / Ref / Matched | Precision | Recall | F1 |", "| --- | --- | --- | --- | --- |"]
    for tag, split in (("v1-frozen", "test"), ("v1.1", "test"), ("v1-frozen", "dev"), ("v1.1", "dev")):
        d = R.get(tag, {}).get(split)
        lab = LABEL[(tag, split)]
        L.append(_row(f"**{lab} — headline**" if split == "test" else f"{lab} — headline", d and d["headline"]))
        L.append(_row(f"{lab} — strict (+ basis)", d and d["strict"]))
        L.append(_row(f"{lab} — lenient (period + values)", d and d["lenient"]))
        if split == "dev":
            L.append(_row(f"{lab} — headline, excluding NVDA/CRM", d and d["dev_excluding_nvda_crm"]))
    L += ["", "Headline match: metric + period + values ±0.5%.", ""]
    if subsets and t11 is not None:
        L += ["## Where the v1 → v1.1 test change comes from", "",
              "| Version | Test subset | Sys / Ref / Matched | False positives | Precision | Recall | F1 |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
        for x in subsets:
            L.append(f"| {x['tag']} | {x['subset']} | {x['n_system']} / {x['n_reference']} / {x['matched']} | {x['false_positives']} | "
                     f"{_f(x['precision'])} | {_f(x['recall'])} | {_f(x['f1'])} |")
        e1, e2 = test["errors"]["fp_categories_all"], t11["errors"]["fp_categories_all"]
        L += ["", "On dev, v1.1 raised precision and recall. On test, recall rose mainly through the 9 diagnosed documents, "
              "while on the other 29 documents v1.1 added false positives with few new matches, so test precision fell. "
              f"False-positive categories, v1 → v1.1: period differs {e1.get('period differs from reference', 0)} → "
              f"{e2.get('period differs from reference', 0)}; no reference counterpart {e1.get('no reference counterpart', 0)} → "
              f"{e2.get('no reference counterpart', 0)}; same metric+period, different values "
              f"{e1.get('same metric+period, different values', 0)} → {e2.get('same metric+period, different values', 0)}. "
              "The wider period rules let through items that v1 rejected, some with the wrong period: quarter guidance written "
              "as \"3Q 2026\" or \"third-quarter 2026\" is not recognised as a quarter, so the bare-year rule makes it full-year; "
              "and full-year guidance is given a quarter from a multi-column header (\"Third Quarter | Full Year\") or from "
              "the relative-quarter rule (audit T4, open; to be measured on dev).", ""]
    L += [
          "## Direction and fields", "",
          "| Run | Direction accuracy (headline matches) | Field accuracy on value matches: metric / period / basis / unit (n) |",
          "| --- | --- | --- |"]
    for tag, split in (("v1-frozen", "test"), ("v1.1", "test"), ("v1-frozen", "dev"), ("v1.1", "dev")):
        d = R.get(tag, {}).get(split)
        if d is None:
            continue
        di, fa = d["direction"], d["fields_on_value_matches"]
        L.append(f"| {LABEL[(tag, split)]} | {_f(di['accuracy'])} ({di['correct']}/{di['n']}; {di['excluded_reference_unknown']} "
                 f"excluded, reference `unknown`) | {_f(fa['metric'])} / {_f(fa['period'])} / {_f(fa['basis'])} / {_f(fa['unit'])} "
                 f"({fa['n']}) |")
    L += ["", f"v1 test, reference → system direction: "
          f"{', '.join(f'{k} {v}' for k, v in test['direction']['confusion_reference_to_system'].items())}.", "",
          "## Adjusting for reference-label error (v1 test)", "",
          "The reference is not ground truth. Human verification of a 60-label sample checked *future / numbers / period*:", "",
          f"- **Primary: {adj['primary']['correct']}/{adj['primary']['n']} labels confirmed fully correct = {_f(adj['primary']['rate'])} "
          f"(95% CI {adj['primary']['ci95'][0]:.3f}–{adj['primary']['ci95'][1]:.3f}).** The {adj['primary']['n'] - adj['decided_only']['n']} "
          f"labels with a \"not sure\" answer count as not confirmed.",
          f"- Secondary: {adj['decided_only']['correct']}/{adj['decided_only']['n']} of labels with no \"not sure\" answer = "
          f"{_f(adj['decided_only']['rate'])} (95% CI {adj['decided_only']['ci95'][0]:.3f}–{adj['decided_only']['ci95'][1]:.3f}).",
          f"- Miss rate: {_f(adj['miss_rate'])} (95% CI {adj['miss_rate_ci95'][0]:.3f}–{adj['miss_rate_ci95'][1]:.3f}) per unlabelled "
          f"numeric sentence.", "",
          "What this implies for the raw v1 test numbers (headline level):", "",
          f"- **Recall** (raw {_f(test['headline']['recall'])}). Reference items that are not real guidance are counted as system "
          f"misses but should not be. At the primary agreement rate, recall would be at most "
          f"**{_f(adj['recall_upper_primary_point'])}**; at its lower bound, at most {_f(adj['recall_upper_primary_lower_ci'])}. "
          f"With the decided-only figure (lower bound), at most {_f(adj['recall_upper_decided_lower_ci'])}. These are upper bounds: "
          f"they assume every unconfirmed reference item is one the system missed.",
          f"- **Precision** (raw {_f(test['headline']['precision'])}). A system item can only be real guidance the reference missed if "
          f"the reference has nothing like it in that document: {adj['fps_without_reference_counterpart']} of the "
          f"{test['headline']['n_system'] - test['headline']['matched']} false positives are of that kind. If every one of them were real, "
          f"precision would be at most **{_f(adj['precision_upper_if_all_unreferenced_fps_are_real'])}**. The measured reference miss rate "
          f"({_f(adj['miss_rate'])}) suggests few of them are. The other false positives overlap a reference item (same values or same "
          f"metric and period) and disagree with it on a field.",
          "- **Strict equals headline on test** because basis is almost always `unspecified` on both sides (the reference and the "
          "system both set basis from the words GAAP / non-GAAP in the text, audit D36), so the basis check rarely bites.",
          "- **Not covered by verification:** metric, basis, scope and growth-vs-level (audit V1–V5). Strict and headline scores "
          "depend on the reference's metric and basis, so they can be pulled down by reference errors there; the lenient score "
          "(period + values) rests on verified fields only.", "",
          "## Error analysis — v1 test", "",
          "This is the analysis that led to v1.1 (audit T1–T3: 9 test documents produced zero items because the period checks "
          "rejected the model's items).", ""]
    L += _error_tables(test)
    if t11 is not None and "errors" in t11:
        L += ["", "## Error analysis — v1.1 test (after error diagnosis on test)", ""]
        L += _error_tables(t11)
    L += ["", "## Operations (test)", "", "| Measure | v1 | v1.1 |", "| --- | --- | --- |"]
    o, o11 = test["operations"], (t11 or {}).get("operations") or {}

    def op(label, f):
        L.append(f"| {label} | {f(o) if o else '—'} | {f(o11) if o11 else '—'} |")
    op("Filings run", lambda x: f"{x.get('filings')} (failed: {x.get('failed_runs')})")
    op("LLM calls per filing", lambda x: f"mean {x.get('llm_calls_per_filing_mean')}, median {x.get('llm_calls_per_filing_median')}")
    op("Tokens per filing (mean)", lambda x: f"{x.get('tokens_in_per_filing_mean')} in / {x.get('tokens_out_per_filing_mean')} out")
    op("Cost per filing", lambda x: f"${x.get('cost_per_filing_mean_usd')} (total ${x.get('cost_total_usd')})")
    op("Latency per filing", lambda x: f"p50 {x.get('latency_per_filing_p50_s')} s, p95 {x.get('latency_per_filing_p95_s')} s")
    op("Latency per LLM call", lambda x: f"p50 {x.get('llm_call_latency_p50_s')} s, p95 {x.get('llm_call_latency_p95_s')} s")
    op("LLM call errors", lambda x: f"{x.get('llm_errors')}")
    L += ["", "## Definitions", "",
          "- **Headline match**: same document, same normalised metric, same canonical period, low and high within 0.5% "
          "(after unit scaling). One-to-one, closest values first. **Strict** adds basis; **lenient** drops metric.",
          "- System items are per document: a signal merged across press release and CFO commentary counts in each document "
          "that states it; the same item twice in one document counts once. Reference items are accepted level items, "
          "deduplicated per document. Reference deltas (none in this set) are excluded.",
          "- **Value match** (for field accuracy): same document, low and high within 0.5%.",
          "- Direction is scored only where the reference direction is raised / lowered / maintained / initiated.",
          "- Each version and split runs in a fresh workspace (`data/eval/<tag>/<split>/`): prior-quarter linking and "
          "retrieval context only see that run's own output.", ""]
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    R: dict[str, dict[str, dict | None]] = {}
    meta: dict[str, dict] = {}
    for tag in TAGS:
        R[tag] = {}
        for split in ("test", "dev"):
            R[tag][split] = evaluate(split, with_errors=(split == "test"), tag=tag) if has_run(tag, split) else None
            p = REPO / "data" / "eval" / tag / f"run_meta_{split}.json"
            if p.exists() and tag not in meta:
                meta[tag] = json.loads(p.read_text())
        if any(R[tag].values()):
            (REPO / "data" / "eval" / tag / "scores.json").write_text(json.dumps(R[tag], indent=1, default=str))
    adj = reference_adjustment(R["v1-frozen"]["test"])
    md = render(R, adj, meta, subset_change())
    if args.write:
        RESULTS_MD.write_text(md, encoding="utf-8")
    print(md[md.index("## Headline table"):md.index("## Direction and fields")])


if __name__ == "__main__":
    main()
