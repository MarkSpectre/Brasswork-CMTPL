"""Command-line entry point for the pipeline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .config import ConfigError
from .run import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m pipeline",
        description=(
            "Validate Brasswork Makerspace applications, run deterministic rule "
            "checks, and produce advisory review drafts."
        ),
    )
    parser.add_argument(
        "--input",
        required=True,
        metavar="DIR",
        help="folder containing applications.jsonl and areas.json",
    )
    parser.add_argument(
        "--output",
        required=True,
        metavar="DIR",
        help="folder for generated files (must not be inside --input)",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="make no network calls; Phase 1 already makes none",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="print rejected and superseded records",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except Exception:
        pass

    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        result = run_pipeline(
            input_dir=Path(args.input),
            output_dir=Path(args.output),
            offline=args.offline,
        )
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"Input lines: {result.total_lines}")
    print(f"Valid submissions: {result.valid_submissions}")
    print(f"Rejected: {result.rejected} -> {result.output_dir / 'rejected.csv'}")
    print(f"Superseded: {result.superseded} -> {result.output_dir / 'superseded.csv'}")
    print(f"Current applications: {result.current} -> {result.output_dir / 'current_applications.jsonl'}")
    print(f"Rule checks: {result.rule_checks} -> {result.output_dir / 'rule_checks.csv'}")
    print(f"Drafts ({result.draft_mode}): {result.drafts} -> {result.output_dir / 'drafts.jsonl'}")
    print(f"Run metadata: {result.output_dir / 'run_meta.json'}")

    if args.verbose:
        # Re-read the small output files only to give the operator a useful
        # summary. This is not needed for normal runs.
        import csv

        rejected_path = result.output_dir / "rejected.csv"
        with rejected_path.open("r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                print(
                    f"  rejected line {row['line_number']}: "
                    f"{row['application_id'] or '(unknown id)'}: {row['reason']}"
                )

        superseded_path = result.output_dir / "superseded.csv"
        with superseded_path.open("r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                print(
                    f"  superseded {row['application_id']} -> {row['replaced_by']}"
                )

    return 0
