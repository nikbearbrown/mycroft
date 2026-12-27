"""Step 5 (Sprint 5 portion): near-match candidates + rules baseline suggestions.

XGBoost and the LLM are added in Sprint 6. Every item stays 'unreviewed'; this
step attaches hypotheses and evidence, nothing more.
"""

from __future__ import annotations

from collections import Counter

from . import nearmatch, rules
from .schema import ExceptionItem
from .steps import now


def run_suggestions(exceptions_doc: dict) -> dict:
    db = exceptions_doc["duckdb"]
    items = exceptions_doc["exceptions"]
    cands = nearmatch.candidates(db, items)
    rule_suggestions = rules.suggest_all(db, items, cands)

    out_items = []
    for e in items:
        s = rule_suggestions[e["exception_id"]]
        item = ExceptionItem(**{**e, "suggestions": (s,)})  # re-validated; status stays unreviewed
        out_items.append(item.model_dump(mode="json"))

    by_class = Counter(i["suggestions"][0]["suggested_class"] for i in out_items)
    return {
        "step": "run-approved-tools", "period": exceptions_doc["period"],
        "sources_run": ["splink near-match", "rules"],
        "sources_pending": {"xgboost": "Sprint 6", "llm": "Sprint 6"},
        "near_match_threshold": nearmatch.THRESHOLD,
        "near_match_candidates": cands.to_dict(orient="records"),
        "rules_suggestions_by_class": dict(sorted(by_class.items())),
        "rules_abstained": sum(i["suggestions"][0]["abstained"] for i in out_items),
        "all_unreviewed": all(i["status"] == "unreviewed" for i in out_items),
        "exceptions": out_items,
        "generated_at": now(),
    }
