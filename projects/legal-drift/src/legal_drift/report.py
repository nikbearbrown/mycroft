"""Assemble the final JSON report."""

from __future__ import annotations

import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from legal_drift import __version__
from legal_drift.models import (
    AnalysisInfo,
    ChangeType,
    Clause,
    ClauseChange,
    DriftReport,
    ReportChange,
    RiskAssessment,
    RiskLevel,
    Summary,
)


def build_report(
    *,
    old_name: str,
    new_name: str,
    old_clauses: list[Clause],
    new_clauses: list[Clause],
    changes: list[ClauseChange],
    assessments: dict[str, RiskAssessment] | None = None,
    analysis: AnalysisInfo | None = None,
) -> DriftReport:
    report_changes = []
    for c in changes:
        rc = ReportChange(**c.model_dump())
        a = (assessments or {}).get(c.change_id)
        if a is not None:
            rc.risk_level = a.risk_level
            rc.category = a.category
            rc.explanation = a.explanation
            rc.affected_party = a.affected_party
            rc.recommendation = a.recommendation
        report_changes.append(rc)

    by_type = Counter(c.change_type.value for c in changes)
    summary = Summary(
        total_changes=len(changes),
        by_type={t.value: by_type.get(t.value, 0) for t in ChangeType},
    )
    if assessments is not None:
        by_risk = Counter(rc.risk_level.value for rc in report_changes if rc.risk_level)
        summary.by_risk = {lvl.value: by_risk.get(lvl.value, 0) for lvl in RiskLevel}

    return DriftReport(
        tool_version=__version__,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        old_document=old_name,
        new_document=new_name,
        clauses={"old": len(old_clauses), "new": len(new_clauses)},
        analysis=analysis,
        summary=summary,
        changes=report_changes,
    )


def to_json(report: DriftReport) -> str:
    return report.model_dump_json(indent=2) + "\n"


def write_report(report: DriftReport, path: str | Path | None) -> None:
    """Write to a file, or to stdout when path is None or '-'."""
    data = to_json(report)
    if path is None or str(path) == "-":
        sys.stdout.write(data)
        return
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data, encoding="utf-8")


def highest_risk(report: DriftReport) -> RiskLevel | None:
    levels = [c.risk_level for c in report.changes if c.risk_level is not None]
    return max(levels, key=lambda lvl: lvl.rank) if levels else None


def format_summary(report: DriftReport) -> str:
    """Short human-readable summary for the terminal (stderr)."""
    s = report.summary
    lines = [
        f"{report.old_document} -> {report.new_document}: "
        f"{report.clauses['old']} -> {report.clauses['new']} clauses, "
        f"{s.total_changes} change(s)"
    ]
    if s.total_changes:
        types = ", ".join(f"{n} {t}" for t, n in s.by_type.items() if n)
        lines.append(f"  by type: {types}")
    if s.by_risk is not None and s.total_changes:
        lines.append(
            f"  by risk: {s.by_risk['high']} high, {s.by_risk['medium']} medium, {s.by_risk['low']} low"
        )
        for c in report.changes:
            if c.risk_level is RiskLevel.HIGH:
                section = c.new_section or c.old_section
                lines.append(f"  [HIGH] {c.change_id} {c.change_type.value}: {section}")
    if report.analysis:
        a = report.analysis
        lines.append(
            f"  {a.model} (effort {a.effort}): {a.requests} request(s), "
            f"{a.input_tokens:,} input / {a.output_tokens:,} output tokens"
        )
    return "\n".join(lines)
