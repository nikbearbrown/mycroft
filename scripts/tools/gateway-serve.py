"""Purpose: Serve a recipe's LLM call through the inference gateway, or plan it.
Input: JSON-compatible data from logs/, data/, or stdin -- an llm-handoff spec
       or a {task_type, text} payload.
Output: JSON-compatible node result for downstream recipe steps.
Side effects: A live model call ONLY with --approved, plus a logbook row for
       every attempt made. Without --approved this plans and calls nothing.
Idempotent: Planning is. Serving is not: models are not deterministic.
Recipe: any. This is a generic step -- point a recipe's Script Locations row
       at it rather than copying it.

A recipe adopts the gateway by adding two rows to its own markdown, since
`snickerdoodle run <recipe> --step <slug>` reads the Step Commands and Script
Locations tables and spawns this script. Nothing is imported, nothing is
registered elsewhere.

The thinking lives in scripts/gateway/recipe.py, which has an importable name
and unit tests. This file is the entry point.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gateway.recipe import run


def load_input(raw: str | None) -> Any:
    if not raw:
        return {}
    candidate = Path(raw)
    return json.loads(candidate.read_text(encoding="utf-8-sig")
                      if candidate.exists() else raw)


def emit(data: Any, output_path: str | None = None) -> None:
    text = json.dumps(data, indent=2, sort_keys=True, default=str)
    if output_path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
    print(text)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Serve a recipe's LLM call through the gateway, or plan it.")
    parser.add_argument("--input", help="JSON string or path to a JSON file.")
    parser.add_argument("--output", help="Optional path to write JSON output.")
    parser.add_argument("--approved", action="store_true",
                        help="Gate 5 has cleared: make the live call.")
    parser.add_argument("--tier", help="Force a tier (measurement, not serving).")
    parser.add_argument("--max-tokens", type=int, help="Override the budget.")
    parser.add_argument("--workflow", default="unnamed",
                        help="The recipe this step belongs to.")
    args = parser.parse_args()

    result, code = run(load_input(args.input), approved=args.approved,
                       tier=args.tier, max_tokens=args.max_tokens,
                       workflow=args.workflow,
                       api_key=os.environ.get("GROQ_API_KEY"))
    emit(result, args.output)
    return code


if __name__ == "__main__":
    raise SystemExit(main())