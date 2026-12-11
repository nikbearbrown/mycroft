"""Week 9: the read-only `debt_signals` tool surface (DESIGN.md §6) answers its four tools with bounded output and never
serves a record the signal contract refused."""

import json

from ai_debt_tracker.mcp_servers.signals_core import PAGE, SignalStore


def _rec(cik, q, name="Co", bonds=1e9):
    ep = f"{cik}-{q}"
    return {"episode": ep, "company": name, "company_cik": cik, "quarter_end": q, "group": "hyperscaler",
            "total_debt": {"usd": bonds * 1.2, "bonds_usd": bonds},
            "maturity_wall": {"next_12m_usd": 1e8, "next_24m_usd": 2e8, "resolution": "year"},
            "average_coupon_pct": 4.5, "unannounced_share": None,
            "not_computed": {"unannounced_share": "needs the next report"}}


def _write(d, recs, refused=(), years=40):
    (d / "signals").mkdir(parents=True)
    (d / "episodes").mkdir()
    for r in recs:
        (d / "signals" / f"{r['episode']}.json").write_text(json.dumps(r), encoding="utf-8")
        bad = r["episode"] in refused
        led = {"instruments": [{"kind": "bond", "maturity_year": 2026 + k, "amount_usd": 1e8} for k in range(years)]}
        (d / "episodes" / f"{r['episode']}.json").write_text(json.dumps(
            {"episode": r["episode"], "ledger": led,
             "signal_contract": {"valid": not bad, "problems": ["total_debt.usd below zero"] if bad else []}}),
            encoding="utf-8")
    groups = {"all": {"companies": len(recs), "bonds_usd": 5e9, "net_new_borrowing_usd": 1e9, "total_debt_usd": 6e9},
              **{f"g{k}": {"companies": 1, "bonds_usd": k * 1e8, "net_new_borrowing_usd": 0, "total_debt_usd": 0}
                 for k in range(30)}}
    (d / "sector_index.json").write_text(json.dumps(
        {"records": [{"quarter_end": "2025-03-31", "groups": groups},
                     {"quarter_end": "2025-06-30", "groups": groups}],
         "validation": {"2025-06-30": ["net_new_borrowing missing"]}}), encoding="utf-8")


def _store(tmp_path, **kw):
    recs = [_rec(1, "2025-03-31"), _rec(1, "2025-06-30")] + [_rec(100 + k, "2025-03-31") for k in range(45)]
    _write(tmp_path, recs, **kw)
    return SignalStore(tmp_path)


def test_company_debt_latest_and_quarter(tmp_path):
    s = _store(tmp_path)
    assert s.company_debt(1)["quarter"] == "2025-06-30"
    r = s.company_debt(1, "2025-03-31")
    assert r["found"] and r["summary"].startswith("Co 2025-03-31: total debt $1.20 bn")
    miss = s.company_debt(1, "2019-12-31")
    assert not miss["found"] and miss["quarters_available"] == ["2025-03-31", "2025-06-30"]


def test_refused_record_is_not_served_as_a_number(tmp_path):
    s = _store(tmp_path, refused={"1-2025-06-30"})
    r = s.company_debt(1)
    assert r["refused_by_contract"] and "record" not in r and r["problems"] == ["total_debt.usd below zero"]


def test_maturity_wall_pages_by_year(tmp_path):
    s = _store(tmp_path)
    a = s.maturity_wall(1)
    assert len(a["by_year"]) == PAGE and a["next_cursor"] == PAGE and a["by_year"][0] == {"year": 2026, "usd": 1e8}
    b = s.maturity_wall(1, a["next_cursor"])
    assert b["by_year"][0]["year"] == 2026 + PAGE and len(b["by_year"]) == PAGE and b["next_cursor"] is None
    assert len(a["walls_by_quarter"]) == 2
    assert not s.maturity_wall(999)["found"]


def test_sector_index_bounded_and_refused_quarter(tmp_path):
    s = _store(tmp_path)
    r = s.sector_index("2025-03-31")
    assert r["summary"].startswith("AI debt index 2025-03-31: 47 companies")
    assert len(r["groups"]) == PAGE and r["groups_not_shown"] == 30 - PAGE
    assert list(r["groups"])[0] == "g29"                     # largest bonds first
    latest = s.sector_index()
    assert latest["quarter"] == "2025-06-30" and latest["refused_by_contract"] and "groups" not in latest


def test_unannounced_says_why_null_and_pages(tmp_path):
    s = _store(tmp_path)
    a = s.unannounced("2025-03-31")
    assert "0 of 46" in a["summary"] and "not computed" in a["summary"]
    assert len(a["companies"]) == PAGE and a["companies"][0]["why_null"] == "needs the next report"
    assert s.unannounced("2025-03-31", 40)["next_cursor"] is None
    assert not s.unannounced("2030-12-31")["found"]


def test_every_answer_is_bounded(tmp_path):
    s = _store(tmp_path)
    answers = [s.company_debt(1), s.maturity_wall(1), s.sector_index("2025-03-31"), s.unannounced("2025-03-31")]
    for a in answers:
        assert a["summary"] and len(json.dumps(a)) < 8000


def test_server_registers_four_tools(monkeypatch, tmp_path):
    import asyncio
    import importlib

    monkeypatch.setenv("AI_DEBT_SIGNALS_RUN", str(tmp_path))
    from ai_debt_tracker.mcp_servers import debt_signals
    debt_signals = importlib.reload(debt_signals)
    names = {t.name for t in asyncio.run(debt_signals.mcp.list_tools())}
    assert names == {"company_debt", "maturity_wall", "sector_index", "unannounced"}
