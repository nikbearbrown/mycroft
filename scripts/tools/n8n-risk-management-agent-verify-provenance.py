"""Purpose: Step 1 of recipes/n8n-risk-management-agent.md: verify that the run rests on the declared source.
Input: the recipe (its node table and its "Original n8n workflow JSON" input), that workflow JSON, the run envelope
       (data/raw/n8n-risk-management-agent/run-envelope.json, for the run's date) and the approval record at
       logs/gate-decisions/n8n-risk-management-agent-approval.json if one exists.
Output: logs/n8n-risk-management-agent-provenance-<YYYY-MM-DD>.json with workflow, source_paths, exists, parsed_ok,
        approval_state, checked_at (the recipe's step-1 fields) plus node_table_match, workflow_sha256, placeholders (every
        YOUR_... value the workflow still carries, each a credential or id nobody has filled in), credential_scan and findings.
Side effects: writes that one JSON file (unless --no-write). No network, no credential read.
Idempotent: Yes; same inputs give the same record (checked_at is the envelope's as_of unless --now pins another).
Errors: exit 1 if the workflow is missing or unparseable, if its nodes differ from the recipe's node table, or if the
        credential scan finds something that looks like a real key (the record is still written, so the reason is kept).
What it does not say: that the workflow is correct or that its placeholders are acceptable; it says what the file contains.
Recipe: recipes/n8n-risk-management-agent.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SLUG = "n8n-risk-management-agent"
REPO = Path(__file__).resolve().parents[2]
KEY_SHAPES = (r"gsk_[A-Za-z0-9]{20,}", r"sk-[A-Za-z0-9]{20,}", r"AKIA[0-9A-Z]{16}", r"\b[A-Z0-9]{16}\b(?=\W*apikey)")


def recipe_sources(text: str) -> tuple[str | None, list[tuple[str, str]]]:
    m = re.search(r"^\| Original n8n workflow JSON \| JSON \| `([^`]+)` \|", text, re.M)
    nodes, on = [], False
    for line in text.splitlines():
        if line.startswith("| Node Name | Node Type | Classification |"):
            on = True
            continue
        if on:
            if line.startswith("|---"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not line.startswith("|") or len(cells) < 2:
                break
            nodes.append((cells[0], cells[1].strip("`")))
    return (m.group(1) if m else None), nodes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--recipe", default=str(REPO / "recipes" / f"{SLUG}.md"))
    ap.add_argument("--workflow", help="override the workflow path the recipe declares (tests only)")
    ap.add_argument("--envelope", default=str(REPO / f"data/raw/{SLUG}/run-envelope.json"))
    ap.add_argument("--out-dir", default=str(REPO / "logs"))
    ap.add_argument("--now", help="ISO-8601 timestamp for checked_at (reproducible runs)")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true", help="accepted because the recipe's command line names it; sample mode is the only mode this script runs")
    a = ap.parse_args()

    env_path = Path(a.envelope)
    as_of = json.loads(env_path.read_text(encoding="utf-8")).get("as_of") if env_path.exists() else None
    now = a.now or as_of or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    declared, table = recipe_sources(Path(a.recipe).read_text(encoding="utf-8"))
    rel = a.workflow or declared
    findings: list[str] = []
    exists = parsed_ok = node_table_match = False
    wf: dict[str, Any] = {}
    sha = None
    if not rel:
        findings.append("no 'Original n8n workflow JSON' input is declared")
    else:
        p = REPO / rel if not Path(rel).is_absolute() else Path(rel)
        exists = p.is_file()
        if not exists:
            findings.append(f"declared workflow not found: {rel}")
        else:
            raw = p.read_bytes()
            sha = hashlib.sha256(raw).hexdigest()
            try:
                wf = json.loads(raw)
                parsed_ok = isinstance(wf.get("nodes"), list)
            except ValueError as e:
                findings.append(f"workflow JSON does not parse ({rel}): {e}")
    text = (REPO / rel).read_text(encoding="utf-8") if exists and not Path(rel).is_absolute() else ""
    if parsed_ok:
        actual = sorted((n.get("name", ""), n.get("type", "").split(".")[-1]) for n in wf["nodes"])
        node_table_match = actual == sorted(table)
        if not node_table_match:
            findings.append(f"the workflow's {len(actual)} nodes differ from the recipe's node table ({len(table)} rows)")
    placeholders = sorted(set(re.findall(r"YOUR_[A-Z_]+", text)))
    hits = [pat for pat in KEY_SHAPES if re.search(pat, text)]
    credential_scan = {"patterns_checked": len(KEY_SHAPES), "looks_like_a_real_key": bool(hits), "note": "pattern scan only; a clean scan does not prove there is no secret"}
    if hits:
        findings.append("something in the workflow looks like a real key; it must be removed before any run")
    approval = REPO / "logs/gate-decisions" / f"{SLUG}-approval.json"
    approval_state = "recorded" if approval.exists() else "none: no approval record exists, so no live call, external write or model call may run"
    rec = {"workflow": rel, "source_paths": [rel] if rel else [], "exists": exists, "parsed_ok": parsed_ok, "approval_state": approval_state, "checked_at": now,
           "node_table_match": node_table_match, "workflow_sha256": sha, "workflow_node_count": len(wf.get("nodes", [])) if parsed_ok else 0,
           "placeholders": placeholders, "credential_scan": credential_scan, "findings": findings}
    date = now[:10]
    out = Path(a.out_dir) / f"{SLUG}-provenance-{date}.json"
    if not a.no_write:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"exists={exists} parsed_ok={parsed_ok} node_table_match={node_table_match} placeholders={len(placeholders)} approval={approval_state.split(':')[0]}")
    for f in findings:
        print("  -", f, file=sys.stderr)
    return 0 if exists and parsed_ok and node_table_match and not hits else 1


if __name__ == "__main__":
    sys.exit(main())
