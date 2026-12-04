"""Phase 1 orchestration: validate, dedupe, and write the current outputs."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .config import PipelineConfig
from .identity import dedupe
from .io_utils import write_csv, write_json, write_jsonl
from .models import RunResult
from .validation import read_applications


def run_pipeline(
    input_dir: str | Path,
    output_dir: str | Path,
    offline: bool = False,
) -> RunResult:
    """Run validation and supersession and write Phase 1 output files."""

    config = PipelineConfig.create(input_dir, output_dir, offline)
    valid, rejected = read_applications(config.applications_path)
    current, superseded = dedupe(valid)

    write_csv(
        config.rejected_path,
        ["line_number", "application_id", "reason"],
        (
            {
                "line_number": item.line_number,
                "application_id": item.application_id,
                "reason": item.reason,
            }
            for item in rejected
        ),
    )

    write_csv(
        config.superseded_path,
        ["application_id", "replaced_by"],
        (
            {
                "application_id": item.application_id,
                "replaced_by": item.replaced_by,
            }
            for item in superseded
        ),
    )

    write_jsonl(
        config.current_applications_path,
        (application.data for application in current),
    )

    total_lines = len(valid) + len(rejected)
    run_meta = {
        "tool": "brasswork-review-pipeline",
        "version": __version__,
        "phase": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input_dir": str(config.input_dir),
        "output_dir": str(config.output_dir),
        "offline": config.offline,
        "counts": {
            "lines_total": total_lines,
            "valid_submissions": len(valid),
            "rejected": len(rejected),
            "superseded": len(superseded),
            "current": len(current),
        },
    }
    write_json(config.run_meta_path, run_meta)

    return RunResult(
        total_lines=total_lines,
        valid_submissions=len(valid),
        rejected=len(rejected),
        superseded=len(superseded),
        current=len(current),
        output_dir=config.output_dir,
    )
