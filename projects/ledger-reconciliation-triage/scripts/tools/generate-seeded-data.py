"""Generate the seeded sample datasets and their answer keys (Sprint 3).

Creates two datasets with the SAME generator but different settings:
  dev   seed 42,   noise 0.15  - may be inspected while building rules and models
  test  seed 1337, noise 0.30  - held out; graded once, in Sprint 7

Usage (from the project root):
  python scripts/tools/generate-seeded-data.py
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

from recon_triage.generate import generate, write  # noqa: E402

SETS = {
    "dev": {"seed": 42, "noise": 0.15},
    "test": {"seed": 1337, "noise": 0.30},
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="2026-10")
    ap.add_argument("--n-clean", type=int, default=300)
    ap.add_argument("--per-class", type=int, default=8)
    ap.add_argument("--out", default="data/fixtures/seeded")
    ap.add_argument("--keys", default="data/fixtures/answer-keys")
    args = ap.parse_args()

    for name, s in SETS.items():
        params = {"period": args.period, "n_clean": args.n_clean,
                  "per_class": args.per_class, "noise": s["noise"]}
        ds = generate(seed=s["seed"], period=args.period, n_clean=args.n_clean,
                      per_class=args.per_class, noise=s["noise"])
        out_dir = Path(args.out) / name
        key_path = Path(args.keys) / f"answer-key-{name}.json"
        write(ds, out_dir, key_path, s["seed"], params)
        print(f"{name}: {len(ds.subledger)} subledger rows, {len(ds.gl)} GL rows, "
              f"{len(ds.truth)} planted breaks -> {out_dir}  key -> {key_path}")
    print("Next: review the keys, fill in PRE_REGISTRATION.md, then run freeze-answer-key.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
