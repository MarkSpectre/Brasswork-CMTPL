"""Small data containers shared by the pipeline modules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ValidApplication:
    """A parsed submission that met the required-application rules."""

    line_number: int
    data: dict[str, Any]
    submitted_at: datetime


@dataclass(frozen=True)
class RejectedApplication:
    """A line that could not be used, with a human-readable reason."""

    line_number: int
    application_id: str
    reason: str


@dataclass(frozen=True)
class SupersededApplication:
    """An earlier valid submission replaced by a later one."""

    line_number: int
    application_id: str
    replaced_by: str


@dataclass(frozen=True)
class RunResult:
    """Summary returned by :func:`pipeline.run.run_pipeline`."""

    total_lines: int
    valid_submissions: int
    rejected: int
    superseded: int
    current: int
    output_dir: Path
    rule_checks: int = 0
    drafts: int = 0
    draft_mode: str = "offline"
