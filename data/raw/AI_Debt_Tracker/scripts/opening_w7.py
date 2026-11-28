"""Week 7: the opening-ledger reader after P62–P64, on the same 94 dev opening reports as Week 6.

  reread [--dry]   re-read every report with this week's code into `$AI_DEBT_DATA/week7/opening/`. The model's
                   Week 6 answer is reused when code offers it the same candidate tables (its pointing is the same
                   question); a report whose candidate tables changed is asked again (`--dry`: count them, ask
                   nothing). Week 6's readings stay where they were.
  numbers          the headline numbers of Week 6's readings and of this week's, side by side (JSON)

The comparison holds the model's answers fixed wherever it can, so the difference is the code fixes, not the model's
run-to-run variance (Week 6: Broadcom's January 2025 report gave 36 bonds on one run and 22 on the next).
"""

from __future__ import annotations

import json
import sys

from ai_debt_tracker import config
from ai_debt_tracker.graph.nodes import opening as op
from ai_debt_tracker.mcp_servers.edgar_pit_core import PointInTimeEdgar

import opening_eval as oe

W6 = config.data_dir() / "week6" / "opening"
W7 = config.data_dir() / "week7" / "opening"
LOG = config.data_dir() / "logs" / "edgar_pit_week7.jsonl"


class Dry(Exception):
    pass


def reread(dry: bool = False, model: str = "qwen3:4b") -> int:
    import run_episodes as rx
    man = {e["episode_id"]: e for e in rx.dev_episodes()}
    W7.mkdir(parents=True, exist_ok=True)
    asked, changed = 0, []
    for path in sorted(W6.glob("*.json")):
        old = json.loads(path.read_text(encoding="utf-8"))
        out = W7 / path.name
        if not old.get("document"):
            if not dry:
                out.write_text(json.dumps(old, indent=0), encoding="utf-8")
            continue
        if out.exists() and not dry:
            continue
        ep = next(e for e in old["episodes"] if e not in {x["episode"] for x in old.get("refused_for", [])})
        pit = PointInTimeEdgar.for_episode(old["cik"], man[ep]["target_adsh"], log_path=LOG)
        doc, _ = oe.open_main(pit, old["cik"], old["adsh"])
        saved = old["model"]
        state = {"asked": False}

        def ask(tables, form, period, mdl, host, saved=saved, state=state):
            if [t.id for t in tables] == saved.get("tables") and saved.get("raw"):
                try:
                    json.loads(saved["raw"])
                    return saved["raw"]
                except json.JSONDecodeError:
                    pass
            state["asked"] = True
            if dry:
                raise Dry([t.id for t in tables])
            return op.ask_model(tables, form, period, mdl, host)

        rules = op.read_rules(doc, old["period"])
        try:
            agent = op.read_opening(doc, old["form"], old["period"], model=model, ask=ask)
        except Dry as ex:
            changed.append(f"{old['company']} {old['form']} {old['period']}: {saved.get('tables')} -> {ex.args[0]}")
            continue
        if state["asked"]:
            asked += 1
            changed.append(f"{old['company']} {old['form']} {old['period']}: asked again")
        elif saved.get("seconds") is not None:
            agent["seconds"] = saved["seconds"]
        agent["reused_week6_answer"] = not state["asked"]
        if not dry:
            out.write_text(json.dumps(old | {"rules": rules, "model": agent}, indent=0, default=str), encoding="utf-8")
        print(f"{old['company'][:16]:16s} {old['form']:5s} {old['period']} model {len(agent['instruments']):3d} "
              f"(+{agent.get('added_by_code', 0)} by code) total {agent['totals'].get('total_debt')} "
              f"{'ASKED' if state['asked'] else ''}", flush=True)
    print(f"{len(changed)} reports whose candidate tables changed; asked the model {asked} times")
    print("\n".join(changed))
    return 0


def numbers() -> dict:
    out = {}
    for name, d in (("week6", W6), ("week7", W7)):
        oe.OUT = d
        out[name] = oe.score_numbers()
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "numbers"
    if cmd == "reread":
        sys.exit(reread("--dry" in sys.argv))
    print(json.dumps(numbers(), indent=1, default=str))
