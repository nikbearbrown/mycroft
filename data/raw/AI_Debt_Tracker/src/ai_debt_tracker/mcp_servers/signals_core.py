"""The `debt_signals` tool surface (DESIGN.md §6, week 9), without MCP: the published debt signals, read-only, for
Mycroft. The MCP server (`debt_signals.py`) is a thin binding of this class.

It reads one run's output — `signals/<episode>.json` (one company-quarter record each, validated against
`contracts/signals_v1.schema.json` when the run wrote it), `sector_index.json`, and `episodes/<episode>.json` for the
closing ledgers behind the maturity wall. Nothing here computes a signal the run did not compute, writes data, or
clears a gate: a signal is published by the run that made it, and promoting it to `data/verified/` is a human gate (P4).

Output is bounded the way the Private AI Valuation Agent's server bounds it: every answer starts with a one-line
`summary`, lists are cut to `PAGE` entries, and a `next_cursor` (an offset) asks for the rest. A record the contract
refused is never served as a number: it is listed as refused, with the contract's reason.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

PAGE = 20


def _page(rows: list, cursor: int | None) -> tuple[list, int | None]:
    start = max(int(cursor or 0), 0)
    chunk = rows[start:start + PAGE]
    return chunk, (start + PAGE if start + PAGE < len(rows) else None)


def _bn(usd) -> str:
    return "n/a" if usd is None else f"${usd / 1e9:,.2f} bn"


class SignalStore:
    def __init__(self, run_dir: Path):
        self.dir = Path(run_dir)

    # -------------------------------------------------------------------------------- loading
    def _records(self) -> list[dict]:
        out = []
        for p in sorted((self.dir / "signals").glob("*.json")):
            out.append(json.loads(p.read_text(encoding="utf-8")))
        return out

    def _valid(self) -> dict[str, dict]:
        """{episode: contract result} from the episode records the run saved."""
        out = {}
        for p in sorted((self.dir / "episodes").glob("*.json")):
            r = json.loads(p.read_text(encoding="utf-8"))
            out[r["episode"]] = r.get("signal_contract") or {"valid": None, "problems": ["not validated"]}
        return out

    def _company(self, cik: int) -> list[dict]:
        return sorted((r for r in self._records() if r["company_cik"] == int(cik)), key=lambda r: r["quarter_end"])

    # -------------------------------------------------------------------------------- tools
    def company_debt(self, cik: int, quarter: str | None = None) -> dict:
        """One company's signal record for a quarter end (YYYY-MM-DD), or its latest when no quarter is given."""
        recs = self._company(cik)
        if quarter:
            recs = [r for r in recs if r["quarter_end"] == quarter[:10]]
        if not recs:
            have = [r["quarter_end"] for r in self._company(cik)]
            return {"cik": int(cik), "quarter": quarter, "found": False,
                    "summary": "no signal record for this company and quarter",
                    "quarters_available": have[-PAGE:]}
        r = recs[-1]
        v = self._valid().get(r["episode"], {})
        if v.get("valid") is False:
            return {"cik": int(cik), "quarter": r["quarter_end"], "found": True, "refused_by_contract": True,
                    "summary": f"{r['company']} {r['quarter_end']}: the record was refused by the signal contract "
                               f"and is not served", "problems": v.get("problems", [])[:5]}
        td = r["total_debt"]
        return {"cik": int(cik), "quarter": r["quarter_end"], "found": True,
                "summary": (f"{r['company']} {r['quarter_end']}: total debt {_bn(td['usd'])} "
                            f"(bonds {_bn(td['bonds_usd'])}), due in 12 months "
                            f"{_bn(r['maturity_wall']['next_12m_usd'])}, average coupon "
                            + (f"{r['average_coupon_pct']:.2f}%" if r['average_coupon_pct'] is not None else "n/a")),
                "record": r}

    def maturity_wall(self, cik: int, cursor: int | None = None) -> dict:
        """When a company's bonds fall due: its latest closing ledger's bonds by due year (code, from the ledger the
        run saved), and the 12- and 24-month walls of every quarter it has a record for."""
        recs = self._company(cik)
        if not recs:
            return {"cik": int(cik), "found": False, "summary": "no signal record for this company"}
        last = recs[-1]
        ep = self.dir / "episodes" / f"{last['episode']}.json"
        by_year = defaultdict(float)
        n = 0
        if ep.exists():
            led = json.loads(ep.read_text(encoding="utf-8"))["ledger"]
            for i in led.get("instruments", []):
                if i.get("kind") == "bond" and i.get("maturity_year") and i.get("amount_usd"):
                    by_year[int(i["maturity_year"])] += i["amount_usd"]
                    n += 1
        years = [{"year": y, "usd": by_year[y]} for y in sorted(by_year)]
        rows, nxt = _page(years, cursor)
        history = [{"quarter": r["quarter_end"], "next_12m_usd": r["maturity_wall"]["next_12m_usd"],
                    "next_24m_usd": r["maturity_wall"]["next_24m_usd"]} for r in recs][-8:]
        soonest = years[0] if years else None
        return {"cik": int(cik), "found": True, "as_of_quarter": last["quarter_end"],
                "summary": (f"{last['company']} at {last['quarter_end']}: {n} bonds with a due year in "
                            f"{len(years)} years" + (f"; the first, {soonest['year']}, {_bn(soonest['usd'])}"
                                                    if soonest else "")),
                "by_year": rows, "next_cursor": nxt, "walls_by_quarter": history,
                "resolution": last["maturity_wall"]["resolution"]}

    def sector_index(self, quarter: str | None = None) -> dict:
        """The AI debt index for a quarter end: bonds outstanding, net new borrowing and total debt by group."""
        p = self.dir / "sector_index.json"
        if not p.exists():
            return {"found": False, "summary": "no sector index in this run"}
        idx = json.loads(p.read_text(encoding="utf-8"))
        recs = sorted(idx["records"], key=lambda r: r["quarter_end"])
        if quarter:
            recs = [r for r in recs if r["quarter_end"] == quarter[:10]]
        if not recs:
            return {"quarter": quarter, "found": False, "summary": "no sector record for this quarter",
                    "quarters_available": [r["quarter_end"] for r in idx["records"]][-PAGE:]}
        r = recs[-1]
        bad = (idx.get("validation") or {}).get(r["quarter_end"])
        if bad:
            return {"quarter": r["quarter_end"], "found": True, "refused_by_contract": True,
                    "summary": "the sector record was refused by the signal contract and is not served",
                    "problems": bad[:5]}
        groups = r.get("groups", {})
        a = groups.get("all", {})
        order = sorted((g for g in groups if g != "all"), key=lambda g: -groups[g]["bonds_usd"])
        return {"quarter": r["quarter_end"], "found": True,
                "summary": (f"AI debt index {r['quarter_end']}: {a.get('companies', 0)} companies, bonds "
                            f"{_bn(a.get('bonds_usd'))}, net new borrowing {_bn(a.get('net_new_borrowing_usd'))}"),
                "all": a, "groups": {g: groups[g] for g in order[:PAGE]},
                "groups_not_shown": max(len(order) - PAGE, 0)}

    def unannounced(self, quarter: str, cursor: int | None = None) -> dict:
        """The share of each company's change in debt that no filing in the window announced (P10). v1 and v2 do not
        compute it — it needs the next report, which only the grader sees — so the answer says so, per company,
        rather than a number."""
        recs = [r for r in self._records() if r["quarter_end"] == quarter[:10]]
        if not recs:
            return {"quarter": quarter, "found": False, "summary": "no records for this quarter"}
        rows = [{"cik": r["company_cik"], "company": r["company"], "unannounced_share": r["unannounced_share"],
                 "why_null": (r.get("not_computed") or {}).get("unannounced_share")} for r in recs]
        computed = sum(x["unannounced_share"] is not None for x in rows)
        page, nxt = _page(rows, cursor)
        return {"quarter": quarter[:10], "found": True,
                "summary": f"{computed} of {len(rows)} company records for {quarter[:10]} carry an unannounced share"
                           + ("" if computed else "; it is not computed in this version (needs the next report)"),
                "companies": page, "next_cursor": nxt}
