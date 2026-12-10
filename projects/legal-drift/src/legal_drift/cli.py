"""Command-line entry point: ``legal-drift OLD NEW [options]``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import anthropic

from legal_drift import __version__
from legal_drift.analyzer import AnalysisError, Analyzer
from legal_drift.config import EFFORT_LEVELS, load_settings
from legal_drift.differ import diff_clauses
from legal_drift.loader import DocumentError, load_document
from legal_drift.models import AnalysisInfo, RiskLevel
from legal_drift.report import build_report, format_summary, highest_risk, write_report
from legal_drift.segmenter import segment

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_RISK_THRESHOLD = 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="legal-drift",
        description="Detect clause-level changes between two versions of a contract "
        "and flag which are legally significant.",
    )
    p.add_argument("old", type=Path, help="Original version (.txt or .md)")
    p.add_argument("new", type=Path, help="Revised version (.txt or .md)")
    p.add_argument(
        "-o", "--output", help="Write the JSON report to this file (default: stdout)"
    )
    p.add_argument(
        "--diff-only",
        action="store_true",
        help="Only detect changes; skip the Claude risk analysis (no API key needed)",
    )
    p.add_argument("--model", help="Claude model ID (default: claude-opus-5-5)")
    p.add_argument("--effort", choices=EFFORT_LEVELS, help="Reasoning effort (default: high)")
    p.add_argument(
        "--fail-on",
        choices=[lvl.value for lvl in RiskLevel],
        help="Exit with code 2 if any change is at or above this risk level (for CI)",
    )
    p.add_argument("-q", "--quiet", action="store_true", help="Don't print the summary to stderr")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.diff_only and args.fail_on:
        parser.error("--fail-on needs risk levels, so it can't be combined with --diff-only")

    def log(msg: str) -> None:
        if not args.quiet:
            print(msg, file=sys.stderr)

    try:
        old_clauses = segment(load_document(args.old))
        new_clauses = segment(load_document(args.new))
        changes = diff_clauses(old_clauses, new_clauses)

        assessments = None
        analysis = None
        if not args.diff_only:
            settings = load_settings(model=args.model, effort=args.effort)
            if changes:
                analyzer = Analyzer(settings)
                log(f"Analysing {len(changes)} change(s) with {settings.model}...")
                assessments = analyzer.assess(changes)
                analysis = analyzer.info
            else:  # nothing to analyse, so no API call
                assessments = {}
                analysis = AnalysisInfo(model=settings.model, effort=settings.effort)

        report = build_report(
            old_name=args.old.name,
            new_name=args.new.name,
            old_clauses=old_clauses,
            new_clauses=new_clauses,
            changes=changes,
            assessments=assessments,
            analysis=analysis,
        )
        write_report(report, args.output)
    except (DocumentError, AnalysisError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_ERROR
    except anthropic.AuthenticationError:
        print(
            "error: Anthropic API authentication failed. Set ANTHROPIC_API_KEY in .env "
            "(see .env.example) or run `ant auth login`.",
            file=sys.stderr,
        )
        return EXIT_ERROR
    except anthropic.RateLimitError:
        print("error: rate limited by the Anthropic API after retries; try again later.", file=sys.stderr)
        return EXIT_ERROR
    except anthropic.APIConnectionError:
        print("error: could not reach the Anthropic API; check your network.", file=sys.stderr)
        return EXIT_ERROR
    except anthropic.APIStatusError as e:
        print(f"error: Anthropic API returned {e.status_code}: {e.message}", file=sys.stderr)
        return EXIT_ERROR
    except anthropic.AnthropicError as e:  # e.g. no credentials configured at all
        print(f"error: {e}", file=sys.stderr)
        return EXIT_ERROR

    log(format_summary(report))
    if args.output and args.output != "-":
        log(f"Report written to {args.output}")

    if args.fail_on:
        top = highest_risk(report)
        if top is not None and top.rank >= RiskLevel(args.fail_on).rank:
            return EXIT_RISK_THRESHOLD
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
