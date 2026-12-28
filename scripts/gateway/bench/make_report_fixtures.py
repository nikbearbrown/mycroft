"""Derive the contradiction_report fixture set from the real handoff requests.

Why a script and not hand-typed fixtures: every field below is a function of
the request the agent actually sent, so the answer key can be re-derived and
checked against its source (P3). Nothing here is a judgment, and nothing here
was read off a model's answer -- the 2026-11-29 and 2026-12-14 runs exist for
all eleven of these requests, and none of them was opened while writing this.

What the key can and cannot check
---------------------------------
`required_keys` asks only whether a field is present. The four identity fields
are checkable far more strictly than that: a report about Alpha Fixture Co
carries Alpha's ticker, name and resolve id, and a report that carries Delta's
is wrong however well-formed it is. Those three come straight out of the
request header.

`flags` is checked by pattern name, and as of 2026-12-27 it is checked
all-of: every pattern the request flagged must appear. Until then the grader
only did any-of, so the two requests carrying two flags could be answered
half-way -- respond to one contradiction, say nothing about the other, and
the key saw an accepted value and passed it. A wrong value argues with the
key; a missing one is silent, which is why it survived a sprint.

It is still the weakest of the four, because it matches on pattern name
rather than on anything the report concluded.

Difficulty is derived from flag count -- one flag easy, two hard. That is a
stand-in for a judgment, not a judgment, and the labeller may overrule it.

Where the output goes, and why not into the frozen set
------------------------------------------------------
`fixtures/pending/`, not `fixtures/`. Three things go wrong if a draft file
lands in the frozen directory:

  - `check_manifest` sees a file the manifest has never hashed and reports
    drift, and run.py, baseline.py and judge_run.py all exit on drift. The
    whole benchmark stops.
  - It cannot be un-stopped by re-freezing, because `freeze()` refuses a set
    with UNREVIEWED labels. That is the gate working; it just deadlocks.
  - Worst: if the drift check were loosened, `load()` would hand these to
    run.py, which scores routing agreement as routed_tier == expected_tier.
    An unreviewed fixture's expected_tier is null, so eleven drafts would
    count as eleven disagreements and quietly lower the agreement rate.

`load()` globs `*.jsonl` at the top level only, so `pending/` is invisible to
it, to the manifest and to the runners. Promotion is deliberate: a human sets
expected_tier, the file moves up one directory, and the set is re-frozen.

Every fixture lands UNREVIEWED with no expected_tier, which `freeze()` refuses
-- the gate this file must not cross.

Run:  python -I scripts/gateway/bench/make_report_fixtures.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "logs/contradiction-detection-agent/runs/sample-001-clean/llm-handoff"
OUT = (Path(__file__).with_name("fixtures") / "pending"
       / "contradiction_report.jsonl")

REQUIRED_KEYS = ["ticker", "company", "resolve_id", "flags"]

HEADER = re.compile(r"^TICKER:\s*(\S+)\s*\|\s*COMPANY:\s*(.+?)\s*\|\s*RESOLVE_ID:\s*(\S+)\s*$")
FLAG = re.compile(r"^\[Flag (\d+)\]\s*(?:Pattern\s*\d+\s*[^\w\s]\s*)?(.+?)\s*\|\s*Severity:\s*(\S+)\s*$")


def user_message(path: Path) -> str:
    # encoding is pinned: on Windows the default codepage turns every em-dash
    # in these requests into mojibake, and a frozen fixture keeps it forever.
    payload = json.loads(path.read_text(encoding="utf-8")).get("payload", {})
    for message in payload.get("messages", []):
        if message.get("role") == "user":
            return message.get("content", "")
    return ""


def build() -> list[dict]:
    fixtures = []
    for path in sorted(SRC.glob("*.json")):
        text = user_message(path)
        if not text.strip():
            continue  # the five empty requests the recipe skips
        header = HEADER.match(text.splitlines()[0])
        if not header:
            raise SystemExit(f"{path.name}: header did not parse")
        ticker, company, resolve_id = header.groups()
        patterns = [m.group(2) for m in (FLAG.match(l) for l in text.splitlines()) if m]
        if not patterns:
            raise SystemExit(f"{path.name}: no flags parsed")

        fixtures.append({
            "id": f"report-{len(fixtures) + 1:03d}",
            "task_type": "contradiction_report",
            "input": text,
            "expected": {
                "required_keys": list(REQUIRED_KEYS),
                "values": {
                    "ticker": [ticker],
                    "company": [company],
                    "resolve_id": [resolve_id],
                    # all-of: every pattern the request flagged has to be
                    # mentioned. Answering one of FXC's two contradictions and
                    # dropping the other used to grade correct.
                    "flags": {"all": patterns},
                },
            },
            "difficulty": "easy" if len(patterns) == 1 else "hard",
            "provenance": "real",
            "labeled_by": "UNREVIEWED",
            "expected_tier": None,
            "source": str(path.relative_to(ROOT)).replace("\\", "/"),
            "notes": (
                f"{len(patterns)} flag(s). Identity fields derived from the request "
                f"header; flags checked by pattern name. "
                + ("Two flags, checked all-of: both pattern names must appear. "
                   if len(patterns) > 1 else "")
                + "Difficulty derived from flag count, not judged. "
                  "Needs a human: expected_tier, and whether this request's "
                  "evidence is thin enough that the report should say "
                  "INSUFFICIENT_EVIDENCE."
            ),
        })
    return fixtures


def main() -> None:
    fixtures = build()
    OUT.write_text(
        "".join(json.dumps(fx, ensure_ascii=False) + "\n" for fx in fixtures),
        encoding="utf-8")
    easy = sum(f["difficulty"] == "easy" for f in fixtures)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(fixtures)} fixtures "
          f"({easy} easy, {len(fixtures) - easy} hard), all UNREVIEWED")


if __name__ == "__main__":
    main()
