"""Reference labels for the gold set from a strong model of a different family.

    python -m ecis.eval.reference_labels --estimate             # token/cost estimate, no API calls
    python -m ecis.eval.reference_labels --run --max-cost 5     # label all manifest documents

Design (docs/eval/dataset.md):
- The reference model reads each full cleaned document independently with the
  labelling-guide rules. It never sees the extraction system's output.
- Every item goes through the same checks the pipeline uses: the quote must be a
  verbatim sentence / table row of the document (widened to the full unit), and the
  numbers must be literal in it (one range expression, or its own plus-or-minus).
  Items failing a check are kept with status "rejected" and the reason.
- Direction vs prior is computed in code afterwards by comparing midpoints with the
  company's earlier quarter in the set (same metric, basis, period, unit family).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ecis.config.settings import settings
from ecis.eval.build_dataset import GOLD_DIR, REPO_ROOT
from ecis.eval.labels import BASES, METRICS, PERIOD_RE, UNITS, load_manifest

REFERENCE_PATH = GOLD_DIR / "reference_labels.jsonl"
REFERENCE_MODEL = "deepseek-ai/DeepSeek-V4-Pro"
PRICES = {"deepseek-ai/DeepSeek-V4-Pro": (1.30, 2.60)}  # USD per 1M input / output tokens (DeepInfra, 2026-11-18)
PROMPT_VERSION = "ref-v2"
STATED_WORDING = ("raised", "lowered", "maintained", "updated", "narrowed", "revised")

SYSTEM_PROMPT_V1 = f"""You are a meticulous financial analyst building a reference dataset of company guidance.
You will read ONE complete earnings-release document and list EVERY guidance item in it.

A guidance item is a statement BY THE COMPANY of the expected value of a financial metric for a
FUTURE period (a period that has not ended when the document was filed).

Include: revenue, growth rates, margins, operating expenses, EPS, EBITDA, cash flow, capex, tax
rate, other income, share repurchases or dividends stated as a plan with a value, same-store sales,
organic growth; ranges, single values, "approximately X", "at least X", "X plus or minus Y";
values in Outlook / Guidance tables and in sentences; reaffirmed guidance.

Exclude: reported results of completed periods (including "exceeded our guidance"); bookings,
backlog, RPO, pipeline, commitments, customer counts; long-range aspirations without a specific
fiscal period and value; definitions, methodology footnotes, reconciliation formulas, safe-harbor
text; analyst consensus; qualitative guidance with no number ("low-double-digit growth").

Rules:
- quote: copy the FULL sentence or table row that states the value, exactly as written.
- kind: "level" for a guided value; "delta" for "raises/lowers ... BY $X" (a change). If the new
  level is also given, list it separately as a level.
- metric: one of {", ".join(METRICS)}. Growth rates are separate metrics (revenue_growth).
- basis: gaap | non_gaap (adjusted, pro forma, core, excluding items) | gaap_and_non_gaap (one value
  stated for both) | unspecified (the text names neither). Decide from the text only.
- period: the company's FISCAL period in the form FY2027, Q3-FY2027 or H2-FY2027.
- low/high: plain numbers in the unit; a single value gives low = high. "X plus or minus Y%" gives
  low = X*(1-Y/100), high = X*(1+Y/100); "plus or minus N basis points" gives X -/+ N/100.
- unit: one of {", ".join(UNITS)} — as written ("$11.42 billion" -> 11.42 "USD billion").
- "A and B, respectively" for GAAP and non-GAAP gives TWO items, one value each.
- Two values for two measures in one row (reported and constant currency) are two items; note "CC".
- stated_direction: raised / lowered / maintained only if the quote says so (raises, lowers,
  maintains, reaffirms, reiterates, unchanged); otherwise null.
- List each distinct item (same metric, basis, period, values) ONCE, using the clearest quote
  (Outlook sentence, then guidance-table row, then headline).

Respond with JSON only:
{{"items":[{{"quote":"...","kind":"level","metric":"...","basis":"...","period":"FY2027","low":0,"high":0,
"unit":"...","plus_minus":null,"stated_direction":null,"notes":null}}]}}
If the document contains no guidance, return {{"items":[]}}."""

_V1_QUOTE_RULE = "- quote: copy the FULL sentence or table row that states the value, exactly as written.\n"
_V2_QUOTE_RULE = """- quote: ONE contiguous piece of the document, copied character for character:
  * for a sentence or bullet, the full sentence;
  * for a value in a table, the table ROW only. In this document every table row is already one
    line such as "Revenue | Full Year FY27 Guidance | GAAP: $46.1 - $46.4 billion" — copy that
    line exactly as it appears.
  Never join pieces of text with "...", never retype, reorder or reformat a row, never add words.
- context: the lead-in sentence or table title/header that the quote depends on (e.g. "now
  expects:", "Q4 FY2027 Outlook", "Full Year FY27 Guidance"), copied exactly; null if none.
"""
_V1_STATED_RULE = """- stated_direction: raised / lowered / maintained only if the quote says so (raises, lowers,
  maintains, reaffirms, reiterates, unchanged); otherwise null."""
_V2_STATED_RULE = """- stated_direction: the wording in the quote or its context, if any: raised (raises, increases),
  lowered (lowers, reduces, cuts), maintained (maintains, reaffirms, reiterates, unchanged), updated,
  narrowed, revised; otherwise null."""
SYSTEM_PROMPT = (SYSTEM_PROMPT_V1
                 .replace(_V1_QUOTE_RULE, _V2_QUOTE_RULE)
                 .replace(_V1_STATED_RULE, _V2_STATED_RULE)
                 .replace('{"quote":"...","kind"', '{"quote":"...","context":null,"kind"'))
assert SYSTEM_PROMPT != SYSTEM_PROMPT_V1 and '"context"' in SYSTEM_PROMPT
PROMPTS = {"ref-v1": SYSTEM_PROMPT_V1, "ref-v2": SYSTEM_PROMPT}


USER_TEMPLATE = """Company: {ticker}. Document: {exhibit} filed {filing_date} (fiscal period of the report: {period}).

DOCUMENT START
{text}
DOCUMENT END

List every guidance item as JSON."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _doc_text(doc: dict[str, Any]) -> str:
    from ecis.preprocessing.cleaner import clean_file

    return clean_file(REPO_ROOT / doc["raw_path"])


def estimate(docs: list[dict[str, Any]], out_tokens_per_doc: tuple[int, int] = (4000, 12000)) -> dict[str, Any]:
    prompt_tokens = len(SYSTEM_PROMPT) / 3.6 + 150
    inp = sum(d["n_chars"] / 3.6 + prompt_tokens for d in docs)
    pi, po = PRICES[REFERENCE_MODEL]
    lo = (inp * pi + len(docs) * out_tokens_per_doc[0] * po) / 1e6
    hi = (inp * pi + len(docs) * out_tokens_per_doc[1] * po) / 1e6
    return {"model": REFERENCE_MODEL, "documents": len(docs), "input_tokens": round(inp), "usd_low": round(lo, 2),
            "usd_high": round(hi, 2), "assumed_output_tokens_per_doc": out_tokens_per_doc}


# ------------------------------------------------------------------ checks (same as the pipeline)

def check_item(raw: dict[str, Any], text: str) -> tuple[dict[str, Any], list[str]]:
    """Verbatim quote → full unit; numbers literal in it. Returns (item, problems)."""
    from ecis.extraction.guidance_items import _find, _quote_units, find_deltas, quote_values

    problems: list[str] = []
    item = {k: raw.get(k) for k in ("quote", "context", "kind", "metric", "basis", "period", "low", "high", "unit",
                                    "plus_minus", "stated_direction", "notes")}
    item["kind"] = item.get("kind") if item.get("kind") in ("level", "delta") else "level"

    def num(v):
        try:
            return None if v in (None, "", "null") else float(str(v).replace(",", "").replace("$", ""))
        except ValueError:
            return None

    item["low"], item["high"] = num(item["low"]), num(item["high"])
    if item["low"] is not None and item["high"] is None:
        item["high"] = item["low"]
    loc = _find(text, item.get("quote") or "")
    unit = None
    if loc:
        hits = [(a, b) for a, b in _quote_units(text) if a < loc[1] and loc[0] < b]
        if hits:
            unit = (hits[0][0], hits[-1][1])
        else:  # e.g. a heading-like line; keep the exact located span
            unit = loc
    if not unit:
        problems.append("quote_not_verbatim")
    else:
        item["quote"] = text[unit[0]:unit[1]]
        item["quote_start"], item["quote_end"] = unit
        if item["kind"] == "delta":
            if not any(item["low"] is not None and abs(abs(item["low"]) - d["value"]) < 1e-9 for d in find_deltas(item["quote"])):
                problems.append("delta_not_in_quote")
        elif item["low"] is None or quote_values(item["quote"], item["low"], item["high"]) is None:
            problems.append("value_not_in_quote")
    if item.get("context"):
        cloc = _find(text, item["context"])
        item["context_verbatim"] = bool(cloc)
        if cloc:
            item["context"] = text[cloc[0]:cloc[1]]
    stated = (item.get("stated_direction") or "").strip().lower() or None
    stated = {"increased": "raised", "reduced": "lowered", "reaffirmed": "maintained", "reiterated": "maintained"}.get(stated, stated)
    if stated and stated not in STATED_WORDING:
        problems.append("bad_stated_wording")
    item["stated_direction"] = stated
    apply_text_basis(item)
    if item.get("metric") not in METRICS:
        problems.append("unknown_metric")
    if item.get("basis") not in BASES:
        problems.append("bad_basis")
    if not PERIOD_RE.match(str(item.get("period") or "")):
        problems.append("bad_period")
    if item.get("unit") not in UNITS:
        problems.append("bad_unit")
    return item, problems


def apply_text_basis(item: dict[str, Any]) -> None:
    """GAAP / non-GAAP from the quote (value's own clause or table cell), then the recorded
    table context — the same functions the pipeline uses. The model's basis is kept as
    ``basis_model``; ``basis`` is always the text-derived one."""
    from ecis.extraction.guidance_items import _eq, _value_window, basis_from_text, quote_values, split_respectively

    if "basis_model" not in item:
        item["basis_model"] = item.get("basis")
    quote = item.get("quote") or ""
    basis = None
    parts = split_respectively(quote)
    if parts and item.get("low") is not None:
        hit = next((p for p in parts if _eq(p["value"], item["low"]) or _eq(p["value"], item.get("high") or item["low"])), None)
        basis = hit["basis"] if hit else None
    if basis is None:
        qv = quote_values(quote, item.get("low"), item.get("high")) if item.get("low") is not None else None
        window = _value_window(quote, qv[2]) if qv else ""
        basis = basis_from_text(window, quote)
    if basis == "unspecified" and item.get("context") and item.get("context_verbatim", True):
        basis = basis_from_text(item["context"], item["context"])
    item["basis"] = basis


# ------------------------------------------------------------------ run

def label_document(doc: dict[str, Any]) -> list[dict[str, Any]]:
    from ecis.llm import chat
    from ecis.readers.llm_reader import _parse_llm_json

    text = _doc_text(doc)
    user = USER_TEMPLATE.format(ticker=doc["ticker"], exhibit=doc["exhibit_type"], filing_date=doc["filing_date"],
                                period=doc.get("period_of_report"), text=text)
    t0 = time.perf_counter()
    res = chat([{"role": "system", "content": PROMPTS[PROMPT_VERSION]}, {"role": "user", "content": user}],
               model=REFERENCE_MODEL, temperature=0.0, max_tokens=settings.reference_max_tokens,
               purpose="reference_label", ticker=doc["ticker"], json_mode=True)
    data = _parse_llm_json(res.content) or {}
    raw_items = data.get("items") if isinstance(data, dict) else None
    meta = {"doc_id": doc["doc_id"], "model": REFERENCE_MODEL, "prompt_version": PROMPT_VERSION,
            "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "created_at": _now()}
    pi, po = PRICES[REFERENCE_MODEL]
    cost = round((res.prompt_tokens * pi + res.completion_tokens * po) / 1e6, 6)  # independent of LLM_PRICES
    rows = [{**meta, "record": "document", "n_raw_items": len(raw_items or []),
             "parse_ok": isinstance(raw_items, list), "prompt_tokens": res.prompt_tokens,
             "completion_tokens": res.completion_tokens, "cost_usd": cost,
             "seconds": round(time.perf_counter() - t0, 1)}]
    for i, raw in enumerate(raw_items or []):
        if not isinstance(raw, dict):
            continue
        item, problems = check_item(raw, text)
        rows.append({**meta, "record": "item", "ref_id": f"{doc['doc_id']}#{i}", "status": "rejected" if problems else "accepted",
                     "problems": problems, "item": item})
    return rows


def add_directions(rows: list[dict[str, Any]], manifest: list[dict[str, Any]]) -> None:
    """Direction vs the company's earlier quarter, computed in code (midpoints, same tolerances
    as the pipeline). Items whose prior is not in the set: 'initiated' unless the quote states a
    change, in which case 'unknown'."""
    from ecis.extraction.guidance_items import compute_direction, unit_kind

    docs = {m["doc_id"]: m for m in manifest}
    items = [r for r in rows if r.get("record") == "item" and r["status"] == "accepted" and r["item"]["kind"] == "level"]
    for r in items:
        d = docs[r["doc_id"]]
        it = r["item"]
        priors = [p for p in items
                  if docs[p["doc_id"]]["ticker"] == d["ticker"] and docs[p["doc_id"]]["filing_date"] < d["filing_date"]
                  and p["item"]["metric"] == it["metric"] and p["item"]["basis"] == it["basis"]
                  and p["item"]["period"] == it["period"] and unit_kind(p["item"]["unit"]) == unit_kind(it["unit"])]
        if priors:
            prior = max(priors, key=lambda p: docs[p["doc_id"]]["filing_date"])["item"]
            res = compute_direction(prior["low"], prior["high"], it["low"], it["high"], it["unit"], prior["unit"])
            r["direction"], r["prior_ref"] = res["direction"], prior.get("quote", "")[:200]
            r["midpoint_delta"] = res["midpoint_delta"]
        else:
            changed = it.get("stated_direction") in ("raised", "lowered", "updated", "narrowed", "revised")
            r["direction"] = "unknown" if changed else "initiated"


def run(max_cost: float, workers: int = 4, doc_ids: list[str] | None = None, write: bool = True) -> list[dict[str, Any]]:
    manifest = load_manifest()
    docs = [m for m in manifest if not doc_ids or m["doc_id"] in doc_ids]
    est = estimate(docs)
    if est["usd_high"] > max_cost:
        print(f"Estimated up to ${est['usd_high']:.2f} > --max-cost ${max_cost:.2f}; not running.", file=sys.stderr)
        raise SystemExit(2)
    settings.llm_timeout_seconds = max(settings.llm_timeout_seconds, 900.0)  # long documents + reasoning
    spent = 0.0
    rows: list[dict[str, Any]] = []

    def one(doc):
        try:
            return label_document(doc)
        except Exception as exc:
            return [{"doc_id": doc["doc_id"], "record": "document", "error": str(exc)[:300], "model": REFERENCE_MODEL,
                     "prompt_version": PROMPT_VERSION, "created_at": _now()}]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for out in pool.map(one, docs):
            rows.extend(out)
            d = out[0]
            spent += d.get("cost_usd") or 0.0
            n_ok = sum(1 for r in out if r.get("status") == "accepted")
            print(f"{d['doc_id']:<50} items {n_ok}/{d.get('n_raw_items', 0)} ok  ${spent:.3f} total"
                  + (f"  ERROR {d['error']}" if d.get("error") else ""), flush=True)
            if spent > max_cost:
                print("Cost cap reached; stopping.", file=sys.stderr)
                break
    if write:
        add_directions(rows, manifest)
        REFERENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
        REFERENCE_PATH.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return rows


def docs_to_rerun(rows: list[dict[str, Any]], threshold: float = 0.30) -> list[str]:
    per: dict[str, list[int]] = {}
    for r in rows:
        if r.get("record") == "item":
            rej, tot = per.setdefault(r["doc_id"], [0, 0])
            per[r["doc_id"]] = [rej + (r["status"] == "rejected"), tot + 1]
    return sorted(d for d, (rej, tot) in per.items() if tot and rej / tot > threshold)


def recheck(rows: list[dict[str, Any]]) -> None:
    """Re-apply the current code checks (text-derived basis, wording vocabulary) to stored rows
    without calling the model; rows keep their own prompt_version."""
    for r in rows:
        if r.get("record") != "item":
            continue
        it = r["item"]
        stated = (it.get("stated_direction") or "").strip().lower() or None
        it["stated_direction"] = {"increased": "raised", "reduced": "lowered"}.get(stated, stated)
        r["problems"] = [p for p in r.get("problems", []) if p != "bad_stated_wording"]
        if it["stated_direction"] and it["stated_direction"] not in STATED_WORDING:
            r["problems"].append("bad_stated_wording")
        if "quote_not_verbatim" not in r["problems"]:
            apply_text_basis(it)
        if it.get("basis") not in BASES and "bad_basis" not in r["problems"]:
            r["problems"].append("bad_basis")
        if it.get("basis") in BASES:
            r["problems"] = [p for p in r["problems"] if p != "bad_basis"]
        r["status"] = "rejected" if r["problems"] else "accepted"


def rerun(threshold: float, max_cost: float, workers: int = 4) -> dict[str, Any]:
    """Re-label documents whose rejection share exceeds ``threshold`` with the current prompt
    version; keep all other rows; re-apply code checks and directions to everything."""
    old = load_reference()
    targets = docs_to_rerun(old, threshold)
    before = {d: sum(1 for r in old if r.get("doc_id") == d and r.get("record") == "item" and r["status"] == "accepted")
              for d in targets}
    new_rows = run(max_cost, workers, targets, write=False) if targets else []
    kept = [r for r in old if r.get("doc_id") not in targets]
    rows = kept + new_rows
    recheck(rows)
    for r in rows:
        r.pop("direction", None), r.pop("prior_ref", None), r.pop("midpoint_delta", None)
    add_directions(rows, load_manifest())
    REFERENCE_PATH.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    after = {d: sum(1 for r in rows if r.get("doc_id") == d and r.get("record") == "item" and r["status"] == "accepted")
             for d in targets}
    cost = sum(r.get("cost_usd") or 0 for r in new_rows if r.get("record") == "document")
    return {"targets": targets, "before": before, "after": after, "cost_usd": round(cost, 4)}


def select_best_version(current: list[dict[str, Any]], alternative: list[dict[str, Any]],
                        doc_ids: list[str]) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """For each document in ``doc_ids``, keep the rows (current or alternative prompt version)
    with more accepted items under the existing code checks; a tie keeps ``current``. Other
    documents keep their current rows. Directions are recomputed. Returns (rows, decisions)."""
    import copy

    cur = copy.deepcopy(current)
    alt = copy.deepcopy([r for r in alternative if r.get("doc_id") in doc_ids])
    recheck(cur)
    recheck(alt)

    def accepted(rows, d):
        return sum(1 for r in rows if r.get("doc_id") == d and r.get("record") == "item" and r["status"] == "accepted")

    def version(rows, d):
        return next((r.get("prompt_version") for r in rows if r.get("doc_id") == d), None)

    decisions: dict[str, dict[str, Any]] = {}
    out = [r for r in cur if r.get("doc_id") not in doc_ids]
    for d in doc_ids:
        c, a = accepted(cur, d), accepted(alt, d)
        use_alt = a > c
        chosen = [r for r in (alt if use_alt else cur) if r.get("doc_id") == d]
        for r in chosen:
            if r.get("record") == "document":
                r["version_selection"] = {"kept": version(alt if use_alt else cur, d), "accepted_current": c,
                                          "current_version": version(cur, d), "accepted_alternative": a,
                                          "alternative_version": version(alt, d), "rule": "more accepted items; tie keeps current"}
        out.extend(chosen)
        decisions[d] = {"kept": version(alt if use_alt else cur, d), version(cur, d): c, version(alt, d): a}
    for r in out:
        r.pop("direction", None), r.pop("prior_ref", None), r.pop("midpoint_delta", None)
    add_directions(out, load_manifest())
    return out, decisions


def load_reference(path: Path | None = None) -> list[dict[str, Any]]:
    p = path or REFERENCE_PATH
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--estimate", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--max-cost", type=float, default=5.0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--doc", action="append", help="limit to these doc_ids (repeatable)")
    ap.add_argument("--select-best-from", metavar="PATH",
                    help="for documents re-run with a newer prompt, keep whichever version in PATH or the current "
                         "file has more accepted items (tie keeps current)")
    ap.add_argument("--rerun-rejected", type=float, metavar="SHARE",
                    help="re-label only documents whose rejected share exceeds SHARE (e.g. 0.3); keep the rest")
    args = ap.parse_args()
    if args.select_best_from:
        current = load_reference()
        rerun_docs = sorted({r["doc_id"] for r in current if r.get("record") == "document"
                             and r.get("prompt_version") != "ref-v1"})
        rows, decisions = select_best_version(current, load_reference(Path(args.select_best_from)), rerun_docs)
        REFERENCE_PATH.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        for d, dec in decisions.items():
            print(f"  {d:<52} {dec}")
        return
    if args.rerun_rejected is not None:
        out = rerun(args.rerun_rejected, args.max_cost, args.workers)
        print(f"\nRe-ran {len(out['targets'])} documents with {PROMPT_VERSION}, cost ${out['cost_usd']:.3f}")
        for d in out["targets"]:
            print(f"  {d:<52} accepted {out['before'][d]:>3} → {out['after'][d]}")
        return
    if args.run:
        rows = run(args.max_cost, args.workers, args.doc)
        items = [r for r in rows if r.get("record") == "item"]
        docs = [r for r in rows if r.get("record") == "document"]
        print(f"\n{len(docs)} documents, {len(items)} items "
              f"({sum(r['status'] == 'accepted' for r in items)} accepted), "
              f"cost ${sum(r.get('cost_usd') or 0 for r in docs):.3f} → {REFERENCE_PATH}")
    else:
        print(json.dumps(estimate(load_manifest()), indent=1))


if __name__ == "__main__":
    main()
