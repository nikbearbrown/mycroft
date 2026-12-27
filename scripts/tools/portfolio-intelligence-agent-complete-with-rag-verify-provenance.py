"""Purpose: Step 1 of the recipe: the source workflow exists, parses, has the nodes the recipe lists, and is identified by hash.
Input: the recipe and the workflow JSON it declares.
Output: logs/<recipe>-provenance-<date>.json: exists, parsed_ok, node_table_match, sha256, hardcoded values (counted, never copied).
Side effects: writes that file unless --no-write. No network, no credential read.
Idempotent: Yes (the date is the run envelope's as_of).
Errors: exit 1 if the workflow is missing, unparseable or its node names differ from the recipe's table.
Recipe: recipes/portfolio-intelligence-agent-complete-with-rag.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

SLUG = "portfolio-intelligence-agent-complete-with-rag"
REPO = Path(__file__).resolve().parents[2]


def workflow_path(repo: Path) -> Path:
    text = (repo / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8")
    return repo / re.search(r"`(data/mycroft-main/[^`]+\.json)`", text).group(1)


def table_nodes(repo: Path) -> list[str]:
    text = (repo / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8")
    block = text.split("| Node Name | Node Type | Classification |", 1)[1]
    rows = []
    for line in block.splitlines()[2:]:
        if not line.startswith("|"):
            break
        rows.append(line.split("|")[1].strip())
    return rows


def hardcoded(wf: dict) -> dict:
    """Count values the recipe's first stop condition names. The values themselves are not written anywhere."""
    blob = json.dumps(wf)
    return {"email_addresses": len(set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", blob))),
            "local_user_file_paths": len(re.findall(r'"/(?:Users|home)/', blob)),
            "bearer_token_present": bool(re.search(r"Bearer [A-Za-z0-9_\-]{8,}", blob))}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true")
    a = ap.parse_args()
    repo = Path(a.repo)
    wp = workflow_path(repo)
    as_of = json.loads((repo / f"data/raw/{SLUG}/run-envelope.json").read_text())["as_of"]
    rec = {"recipe": SLUG, "workflow": str(wp.relative_to(repo)), "exists": wp.is_file(), "parsed_ok": False, "node_table_match": False, "checked_at": as_of,
           "approval_state": "none", "live_call_performed": False}
    if rec["exists"]:
        data = wp.read_bytes()
        rec["sha256"] = hashlib.sha256(data).hexdigest()
        try:
            wf = json.loads(data)
            rec["parsed_ok"] = True
            names, listed = [n["name"] for n in wf["nodes"]], table_nodes(repo)
            rec["node_count"] = len(names)
            rec["in_workflow_not_in_recipe"] = sorted(set(names) - set(listed))
            rec["in_recipe_not_in_workflow"] = sorted(set(listed) - set(names))
            rec["node_table_match"] = not (rec["in_workflow_not_in_recipe"] or rec["in_recipe_not_in_workflow"])
            rec["hardcoded_values"] = hardcoded(wf)
        except (ValueError, KeyError) as e:
            rec["error"] = str(e)
    if not a.no_write:
        (repo / "logs" / f"{SLUG}-provenance-{as_of[:10]}.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))
    return 0 if rec["node_table_match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
