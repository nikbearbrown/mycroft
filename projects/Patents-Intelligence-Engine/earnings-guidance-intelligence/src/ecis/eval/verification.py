"""Human verification of reference labels (sampled) and agreement statistics.

    python -m ecis.eval.verification --sample      # draw 60 labels + negatives → verification_sample.jsonl
    python -m ecis.eval.verification --summary     # agreement rates from verification.jsonl

Sample:
- LABELS: 60 accepted reference items, stratified by company (seeded round-robin over a
  shuffled company order, so every company is represented before any gets a second item).
- NEGATIVES: for each document that has a sampled label, 2 random sentences / table rows
  that contain a figure ($, %, basis points) and that the reference model did NOT label —
  to estimate what it missed. (Sentences without figures are not sampled: the guide only
  counts guidance with a number.)

Answers (append-only, data/gold/verification.jsonl):
- label:    future? / numbers match the sentence? / period right?   yes | no | unsure
- negative: is this guidance?                                        yes | no | unsure
plus seconds spent per item.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ecis.eval.build_dataset import GOLD_DIR
from ecis.eval.labels import CANDIDATE_RE, load_manifest

SAMPLE_PATH = GOLD_DIR / "verification_sample.jsonl"
ANSWERS_PATH = GOLD_DIR / "verification.jsonl"
SEED = 20261119
N_LABELS = 60          # sized for ~1–2 hours of verification
NEGATIVES_PER_DOC = 2
LABEL_QUESTIONS = ("future", "numbers", "period")
ANSWERS = ("yes", "no", "unsure")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def stratified_by_company(items: list[dict[str, Any]], n: int, seed: int = SEED) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    by_company: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        by_company[it["ticker"]].append(it)
    companies = sorted(by_company)
    rng.shuffle(companies)
    pools = {c: rng.sample(v, len(v)) for c, v in by_company.items()}
    out: list[dict[str, Any]] = []
    while len(out) < n and any(pools.values()):
        for c in companies:
            if pools[c] and len(out) < n:
                out.append(pools[c].pop())
    return out


def build_sample(n_labels: int = N_LABELS, negatives_per_doc: int = NEGATIVES_PER_DOC, seed: int = SEED,
                 reference: list[dict[str, Any]] | None = None, doc_texts: dict[str, str] | None = None) -> list[dict[str, Any]]:
    from ecis.eval.reference_labels import _doc_text, load_reference
    from ecis.preprocessing.units import unit_spans

    manifest = {m["doc_id"]: m for m in load_manifest()}
    reference = reference if reference is not None else load_reference()
    accepted = [{**r, "ticker": manifest[r["doc_id"]]["ticker"], "split": manifest[r["doc_id"]]["split"]}
                for r in reference if r.get("record") == "item" and r.get("status") == "accepted"]
    if not accepted:
        raise SystemExit("No accepted reference labels yet — run: python -m ecis.eval.reference_labels --run")
    labels = stratified_by_company(accepted, n_labels, seed)
    rng = random.Random(seed + 1)
    sample = [{"sample_id": f"L{i:03d}", "type": "label", "doc_id": r["doc_id"], "ref_id": r["ref_id"],
               "ticker": r["ticker"], "split": r["split"], "item": r["item"], "direction": r.get("direction")}
              for i, r in enumerate(labels)]
    doc_texts = doc_texts or {}
    for doc_id in sorted({s["doc_id"] for s in sample}):
        text = doc_texts.get(doc_id) or _doc_text(manifest[doc_id])
        spans = [(r["item"].get("quote_start"), r["item"].get("quote_end")) for r in reference
                 if r.get("doc_id") == doc_id and r.get("record") == "item" and r["item"].get("quote_start") is not None]
        candidates = [(a, b) for a, b in unit_spans(text) if CANDIDATE_RE.search(text[a:b])
                      and not any(sa < b and a < sb for sa, sb in spans)]
        for k, (a, b) in enumerate(rng.sample(candidates, min(negatives_per_doc, len(candidates)))):
            sample.append({"sample_id": f"N{len(sample):03d}", "type": "negative", "doc_id": doc_id,
                           "ticker": manifest[doc_id]["ticker"], "split": manifest[doc_id]["split"],
                           "sentence": text[a:b], "start": a, "end": b, "n_unlabelled_candidates": len(candidates)})
    sample.sort(key=lambda s: (s["doc_id"], s["type"] != "label", s["sample_id"]))
    SAMPLE_PATH.write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sample), encoding="utf-8")
    return sample


def load_sample(path: Path | None = None) -> list[dict[str, Any]]:
    p = path or SAMPLE_PATH
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def record_answer(sample_id: str, answers: dict[str, str], seconds: float, verifier: str, path: Path | None = None) -> None:
    for v in answers.values():
        if v not in ANSWERS:
            raise ValueError(f"answer must be one of {ANSWERS}")
    p = path or ANSWERS_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"sample_id": sample_id, "answers": answers, "seconds": round(seconds, 1),
                            "verifier": verifier, "ts": _now()}) + "\n")


def load_answers(path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Latest answer per sample_id (re-answering an item overrides it)."""
    p = path or ANSWERS_PATH
    out: dict[str, dict[str, Any]] = {}
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                ev = json.loads(line)
                out[ev["sample_id"]] = ev
    return out


def next_unanswered(sample_ids: list[str], answered: set[str], current: str | None) -> str | None:
    """The first unanswered item after ``current`` in the stable sample order (wrapping
    around), or None when everything is answered. Navigation uses IDs, never positions in a
    list that reorders as items get answered."""
    if not sample_ids:
        return None
    start = sample_ids.index(current) + 1 if current in sample_ids else 0
    for sid in sample_ids[start:] + sample_ids[:start]:
        if sid not in answered and sid != current:
            return sid
    return None


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - h, 3), round(c + h, 3))


_MIDPOINT_WORD = re.compile(r"(?i)\bmid-?point\b")


def _restates_midpoint(sentence: str, low: float, high: float) -> bool:
    """True if the sentence says "midpoint" and one of its numbers equals the range's midpoint,
    rounded to the number of decimals written (JNJ: "$11.58 … at the midpoint" for 11.50–11.65)."""
    from ecis.extraction.guidance_items import literal_numbers

    if low == high or not _MIDPOINT_WORD.search(sentence or ""):
        return False
    mid = (low + high) / 2
    for v, a, b in literal_numbers(sentence):
        text = sentence[a:b].replace(",", "")
        decimals = len(text.split(".")[1]) if "." in text else 0
        if abs(mid - v) <= 0.5 * 10 ** (-decimals) + 1e-9:   # within half a unit of the last written digit
            return True
    return False


def classify_guidance_negative(neg: dict[str, Any], reference: list[dict[str, Any]],
                               manifest: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """An unlabelled sentence judged to be guidance is a DUPLICATE if an accepted reference label
    from the same filing (same ticker and filing date — press release or CFO commentary) states
    the same values: its low/high are literal in the sentence (pipeline check), or the sentence
    restates the label's midpoint. When the sentence names a metric, it must be compatible.
    Otherwise it is a MISS."""
    from ecis.extraction.guidance_items import quote_values
    from ecis.extraction.guidance_numbers import parse_metric

    doc = manifest.get(neg["doc_id"])
    if doc is None:
        return {"class": "miss"}
    sentence = neg["sentence"]
    metric = parse_metric(sentence)
    for r in reference:
        if r.get("record") != "item" or r.get("status") != "accepted":
            continue
        d = manifest.get(r["doc_id"])
        if not d or d["ticker"] != doc["ticker"] or d["filing_date"] != doc["filing_date"]:
            continue
        it = r["item"]
        if metric and not (metric == it["metric"] or metric in it["metric"] or it["metric"] in metric):
            continue
        if it.get("low") is None:
            continue
        if quote_values(sentence, it["low"], it["high"]) or _restates_midpoint(sentence, it["low"], it["high"]):
            return {"class": "duplicate", "of": r["ref_id"], "same_document": r["doc_id"] == neg["doc_id"],
                    "metric": it["metric"], "period": it["period"], "low": it["low"], "high": it["high"]}
    return {"class": "miss"}


def summarize(sample: list[dict[str, Any]] | None = None, answers: dict[str, dict[str, Any]] | None = None,
              reference: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    sample = sample if sample is not None else load_sample()
    answers = answers if answers is not None else load_answers()
    labels = [s for s in sample if s["type"] == "label"]
    negs = [s for s in sample if s["type"] == "negative"]
    out: dict[str, Any] = {"labels_sampled": len(labels), "labels_answered": 0, "negatives_sampled": len(negs),
                           "negatives_answered": 0, "per_question": {}, "label_correct": None, "by_split": {}}
    answered = [(s, answers[s["sample_id"]]["answers"]) for s in labels if s["sample_id"] in answers]
    out["labels_answered"] = len(answered)
    for q in LABEL_QUESTIONS:
        vals = [a.get(q) for _, a in answered]
        yes, no, unsure = vals.count("yes"), vals.count("no"), vals.count("unsure")
        out["per_question"][q] = {"yes": yes, "no": no, "unsure": unsure,
                                  "agreement": round(yes / (yes + no), 3) if yes + no else None, "ci95": wilson(yes, yes + no)}
    decided = [(s, a) for s, a in answered if all(a.get(q) in ("yes", "no") for q in LABEL_QUESTIONS)]
    k = sum(1 for _, a in decided if all(a[q] == "yes" for q in LABEL_QUESTIONS))
    out["label_correct"] = {"correct": k, "decided": len(decided), "rate": round(k / len(decided), 3) if decided else None,
                            "ci95": wilson(k, len(decided)), "with_any_unsure": len(answered) - len(decided)}
    for split in ("dev", "test"):
        d = [(s, a) for s, a in decided if s["split"] == split]
        kk = sum(1 for _, a in d if all(a[q] == "yes" for q in LABEL_QUESTIONS))
        out["by_split"][split] = {"correct": kk, "decided": len(d), "rate": round(kk / len(d), 3) if d else None}
    neg_ans = [(s, answers[s["sample_id"]]["answers"].get("is_guidance")) for s in negs if s["sample_id"] in answers]
    out["negatives_answered"] = len(neg_ans)
    from ecis.eval.reference_labels import load_reference

    reference = reference if reference is not None else load_reference()
    manifest = {m["doc_id"]: m for m in load_manifest()}
    yes_items = [s for s, v in neg_ans if v == "yes"]
    classified = {s["sample_id"]: classify_guidance_negative(s, reference, manifest) for s in yes_items}
    dups = [sid for sid, c in classified.items() if c["class"] == "duplicate"]
    misses = [sid for sid, c in classified.items() if c["class"] == "miss"]
    no = sum(1 for _, v in neg_ans if v == "no")
    decided = len(misses) + len(dups) + no
    out["negatives"] = {"yes_guidance": len(yes_items), "duplicates": len(dups), "duplicate_ids": dups,
                        "duplicate_detail": {k: classified[k] for k in dups},
                        "misses": len(misses), "miss_ids": misses, "no": no,
                        "unsure": len(neg_ans) - len(yes_items) - no}
    # miss rate excludes duplicates: share of decided unlabelled sentences that are new guidance
    out["missed_rate"] = {"miss_rate": round(len(misses) / decided, 3) if decided else None,
                          "misses": len(misses), "decided": decided, "ci95": wilson(len(misses), decided),
                          "rate_if_duplicates_counted_as_misses": round(len(yes_items) / decided, 3) if decided else None}
    unsure_ids = sorted(sid for sid, a in answers.items() if sid in {x["sample_id"] for x in sample}
                        and "unsure" in a["answers"].values())
    out["unsure"] = {"count": len(unsure_ids), "ids": unsure_ids}
    secs = [a["seconds"] for a in answers.values() if a["sample_id"] in {s["sample_id"] for s in sample}]
    lab_secs = [answers[s["sample_id"]]["seconds"] for s in labels if s["sample_id"] in answers]
    neg_secs = [answers[s["sample_id"]]["seconds"] for s in negs if s["sample_id"] in answers]
    out["seconds_per_item"] = {
        "mean": round(sum(secs) / len(secs), 1) if secs else None,
        "median": sorted(secs)[len(secs) // 2] if secs else None,
        "mean_label": round(sum(lab_secs) / len(lab_secs), 1) if lab_secs else None,
        "mean_unlabelled_sentence": round(sum(neg_secs) / len(neg_secs), 1) if neg_secs else None,
        "total_minutes": round(sum(secs) / 60, 1) if secs else 0,
    }
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--n", type=int, default=N_LABELS, help="labels to sample")
    ap.add_argument("--negatives", type=int, default=NEGATIVES_PER_DOC, help="unlabelled sentences per sampled document")
    args = ap.parse_args()
    if args.sample:
        s = build_sample(args.n, args.negatives)
        print(f"{sum(x['type'] == 'label' for x in s)} labels from {len({x['ticker'] for x in s if x['type'] == 'label'})} companies, "
              f"{sum(x['type'] == 'negative' for x in s)} unlabelled sentences from {len({x['doc_id'] for x in s if x['type'] == 'negative'})} documents; "
              f"{len(s)} items in total → {SAMPLE_PATH}")
    else:
        print(json.dumps(summarize(), indent=1))


if __name__ == "__main__":
    main()
