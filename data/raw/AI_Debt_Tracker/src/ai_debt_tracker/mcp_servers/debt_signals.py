"""`debt_signals` MCP server (stdio): the tracker's published debt signals, read-only, for Mycroft (DESIGN.md §6).

A thin binding of `signals_core.SignalStore` to the four tool names of DESIGN.md §6. Nothing here writes data or
clears a gate. The run it serves is `AI_DEBT_SIGNALS_RUN` (a directory under `$AI_DEBT_DATA`, e.g. `week9/test_v2`),
else the latest of v2's and v1's test runs that exists.

Run:  python -m ai_debt_tracker.mcp_servers.debt_signals
"""

from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP

from .. import config
from .signals_core import SignalStore


def run_dir():
    d = config.data_dir()
    named = os.environ.get("AI_DEBT_SIGNALS_RUN")
    if named:
        return d / named
    return next((p for p in (d / "week9" / "test_v2", d / "week8" / "test_v1") if (p / "signals").exists()),
                d / "week8" / "test_v1")


STORE = SignalStore(run_dir())
mcp = FastMCP(
    "debt_signals",
    instructions=("Debt signals per company and quarter, computed by code from the AI Debt Tracker's ledgers. "
                  "company_debt(cik, quarter) for one record; maturity_wall(cik) for when a company's bonds fall due; "
                  "sector_index(quarter) for the AI debt index by group; unannounced(quarter) for the share of change "
                  "no filing announced. Every answer starts with a summary; lists are paged with next_cursor. A record "
                  "the signal contract refused is reported as refused, never as a number."),
)


@mcp.tool()
def company_debt(cik: int, quarter: str | None = None) -> dict:
    """One company's debt signals for a quarter end (YYYY-MM-DD); its latest quarter if none is given."""
    return STORE.company_debt(cik, quarter)


@mcp.tool()
def maturity_wall(cik: int, cursor: int | None = None) -> dict:
    """When a company's bonds fall due, by year, from its latest closing ledger; and its 12/24-month walls."""
    return STORE.maturity_wall(cik, cursor)


@mcp.tool()
def sector_index(quarter: str | None = None) -> dict:
    """The AI debt index for a quarter end: bonds outstanding, net new borrowing and total debt, by group."""
    return STORE.sector_index(quarter)


@mcp.tool()
def unannounced(quarter: str, cursor: int | None = None) -> dict:
    """The share of each company's debt change that no filing announced, for a quarter end (null where not computed)."""
    return STORE.unannounced(quarter, cursor)


if __name__ == "__main__":
    mcp.run()
