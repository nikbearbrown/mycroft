"""The draft signal contract (DESIGN.md §4.2, week 7): the JSON Schema every published signal record must satisfy.

The schema lives in `contracts/signals_v1.schema.json` (versioned, separate from the code that fills it). `validate`
returns the list of problems for one record — empty means it conforms. A record that does not conform is not
published; that is a conformance check (SNICKERDOODLE.md verification stack, layer 1), not an audit.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "contracts" / "signals_v1.schema.json"


def schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def validate(record: dict, kind: str = "company_quarter") -> list[str]:
    s = schema()
    sub = {"$schema": s["$schema"], "$defs": s["$defs"]} | s["$defs"][kind]
    v = jsonschema.Draft202012Validator(sub)
    return [f"{'/'.join(map(str, e.path)) or '(record)'}: {e.message}" for e in v.iter_errors(record)]
