"""Shared runner for the step scripts: consistent paths, logging and halt handling."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .steps import Halt, now, write_json

RECIPE = "subledger-to-gl-reconciliation-triage"
RAW_DIR = Path("data/raw") / RECIPE
VERIFIED_DIR = Path("data/verified") / RECIPE
LOG_DIR = Path("logs")


def parser(desc: str) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--input", default="data/fixtures/seeded/dev",
                    help="folder with subledger.csv, gl.csv and manifest.json")
    ap.add_argument("--sample", action="store_true", help="sample mode (the only mode allowed)")
    ap.add_argument("--no-write", action="store_true", help="run checks but write no output file")
    return ap


def run(step: str, fn, out_path_fn, args) -> int:
    try:
        result = fn()
    except Halt as h:
        log = {"step": h.step, "status": "HALT-AWAITING-HUMAN", "findings": h.findings, "at": now()}
        if not args.no_write:
            write_json(LOG_DIR / f"{RECIPE}-{step}-HALT.json", log)
        print(f"[{step}] HALT-AWAITING-HUMAN — {len(h.findings)} finding(s):")
        for f in h.findings:
            print("  -", f)
        return 2
    if args.no_write:
        print(f"[{step}] PASS (no-write)")
    else:
        path = write_json(out_path_fn(result), result)
        print(f"[{step}] PASS -> {path}")
    return 0


def read_json(path: Path) -> dict:
    if not path.exists():
        print(f"missing input {path}: run the previous step first", file=sys.stderr)
        raise SystemExit(2)
    return json.loads(path.read_text(encoding="utf-8"))
