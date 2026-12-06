"""Pipeline orchestration.

Phases implemented here:
- Phase 1: validate, dedupe, write rejected/superseded/current outputs.
- Phase 2: deterministic rule checks against areas.json.
- Phase 3: offline advisory drafts (no network/model calls).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .config import PipelineConfig
from .drafting.llm import LLMConfig
from .drafting.model import draft_all_llm
from .drafting.offline import draft_all
from .identity import dedupe
from .io_utils import write_csv, write_json, write_jsonl
from .models import RunResult
from .rules import evaluate_all
from .validation import read_applications


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_pipeline(
    input_dir: str | Path,
    output_dir: str | Path,
    offline: bool = False,
) -> RunResult:
    """Run the pipeline and write output files.

    The CLI contract accepts --offline now; Phase 3 uses it to force the
    deterministic offline drafter. A real model provider will be wired in later
    phases while keeping the same outputs.
    """

    config = PipelineConfig.create(input_dir, output_dir, offline)
    valid, rejected = read_applications(config.applications_path)
    current, superseded = dedupe(valid)

    # Phase 1 outputs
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

    current_records = [application.data for application in current]
    write_jsonl(config.current_applications_path, current_records)

    # Phase 2: deterministic rule checks
    areas_payload = _read_json(config.areas_path)
    rule_checks = evaluate_all(current_records, areas_payload)
    write_csv(
        config.rule_checks_path,
        ["application_id", "area_id", "check", "result", "detail"],
        (check.as_row() for check in rule_checks),
    )

    # Drafts: offline by default/when requested; LLM when env is configured.
    draft_mode = "offline"
    llm_config = None if config.offline else LLMConfig.from_env()
    if llm_config is None:
        drafts = draft_all(current_records, rule_checks, areas_payload)
        draft_mode = "offline"
    else:
        drafts = draft_all_llm(current_records, rule_checks, llm_config)
        draft_mode = "llm"

    write_jsonl(config.drafts_path, drafts)

    total_lines = len(valid) + len(rejected)
    run_meta = {
        "tool": "brasswork-review-pipeline",
        "version": __version__,
        "phase": 5 if draft_mode == "llm" else 3,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input_dir": str(config.input_dir),
        "output_dir": str(config.output_dir),
        "offline": config.offline,
        "draft_mode": draft_mode,
        "llm_model": llm_config.model if llm_config else None,
        "llm_base_url_host": (llm_config.endpoint.split("/")[2] if llm_config and "://" in llm_config.endpoint else None),
        "counts": {
            "lines_total": total_lines,
            "valid_submissions": len(valid),
            "rejected": len(rejected),
            "superseded": len(superseded),
            "current": len(current),
            "rule_checks": len(rule_checks),
            "drafts": len(drafts),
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
        rule_checks=len(rule_checks),
        drafts=len(drafts),
        draft_mode=draft_mode,
    )
