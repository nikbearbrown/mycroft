"""
G5 link check (link_check.py): does a seeded random sample of a review packet's filing links
resolve on sec.gov?

    export SEC_USER_AGENT="Your Name your-email@example.org"
    python link_check.py reports/review_packet_<run_id>.md            # 25 links, 1 request/s

- Reads only the packet: extracts every EDGAR filing-folder link
  (https://www.sec.gov/Archives/edgar/data/<cik>/<18-digit accession>/), de-duplicates and sorts
  them, then draws a sample with random.Random(seed). The seed is the first 16 hex digits of the
  packet's SHA-256, so anyone with the same packet draws the same sample.
- Every request goes through ingest.SecClient: SEC_USER_AGENT required, 1 request/s by default,
  rates of 10/s or more refused, 403/429 back off and then halt, each request appended to
  data/raw/link_check/request_log.jsonl (URL, status, time; never the User-Agent value).
- A link resolves when SEC answers HTTP 200 and the page names the filing's accession number.
  A 404 is recorded as not resolving; anything else halts the run.
- Writes data/raw/link_check/results_<run_id>.json (packet hash, seed, sample, status per link,
  counts). It does not store or print the User-Agent.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

import ingest

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "data" / "raw" / "link_check"
SAMPLE_SIZE = 25
LINK_RE = re.compile(r"\((https://www\.sec\.gov/Archives/edgar/data/(\d+)/(\d{18})/)\)")
RUN_ID_RE = re.compile(r"review_packet_(isa-\d{8}T\d{6}Z)\.md$")


def extract_links(text: str) -> list[str]:
    """Unique filing-folder links in the packet, sorted."""
    return sorted({m.group(1) for m in LINK_RE.finditer(text)})


def seed_from_sha(sha256_hex: str) -> int:
    return int(sha256_hex[:16], 16)


def draw_sample(links: list[str], seed: int, k: int = SAMPLE_SIZE) -> list[str]:
    if len(links) < k:
        raise ValueError(f"packet has {len(links)} links, fewer than the sample size {k}")
    return random.Random(seed).sample(links, k)


def accession_of(url: str) -> str:
    m = LINK_RE.fullmatch(f"({url})")
    if not m:
        raise ValueError(f"not a filing-folder link: {url}")
    return m.group(3)


def check_link(client: ingest.SecClient, url: str) -> dict:
    resp = client.get(url, allow_404=True)
    if resp is None:
        return {"url": url, "status": 404, "resolves": False, "reason": "HTTP 404"}
    try:
        body = b"".join(ingest.iter_body(resp)).decode("utf-8", "replace")
    finally:
        ingest._close(resp)
    acc = accession_of(url)
    dashed = f"{acc[:10]}-{acc[10:12]}-{acc[12:]}"
    named = acc in body or dashed in body
    return {"url": url, "status": 200, "resolves": named,
            "reason": "HTTP 200, accession named" if named else "HTTP 200, accession not on page"}


def run(packet: Path, client: ingest.SecClient, out_dir: Path = OUT_DIR,
        k: int = SAMPLE_SIZE) -> dict:
    data = packet.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    m = RUN_ID_RE.search(packet.name)
    run_id = m.group(1) if m else packet.stem
    links = extract_links(data.decode("utf-8"))
    seed = seed_from_sha(sha)
    sample = draw_sample(links, seed, k)
    results = [check_link(client, url) for url in sample]
    summary = {
        "packet": packet.name, "packet_sha256": sha, "run_id": run_id,
        "links_in_packet": len(links), "seed": seed,
        "seed_rule": "int(packet_sha256[:16], 16); random.Random(seed).sample(sorted unique links, k)",
        "sample_size": k, "requests": client.requests_made,
        "resolved": sum(r["resolves"] for r in results), "results": results,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"results_{run_id}.json").write_text(json.dumps(summary, indent=2) + "\n",
                                                    encoding="utf-8")
    return summary


def main(argv: list[str] | None = None, env: Mapping[str, str] = os.environ) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("packet", type=Path)
    ap.add_argument("--rate", type=float, default=ingest.DEFAULT_RATE)
    args = ap.parse_args(argv)
    try:
        ua = ingest.require_user_agent(env)
        client = ingest.SecClient(ua, args.rate, OUT_DIR / "request_log.jsonl")
        s = run(args.packet, client)
    except (ingest.IngestError, ValueError) as err:
        print(f"link_check: {err}", file=sys.stderr)
        return 1
    print(f"link_check: {s['resolved']} of {s['sample_size']} resolve · {s['requests']} requests · "
          f"seed {s['seed']} · results_{s['run_id']}.json")
    return 0 if s["resolved"] == s["sample_size"] else 2


if __name__ == "__main__":
    sys.exit(main())
