"""Shared pytest helpers."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from pipeline.models import ValidApplication


@pytest.fixture
def make_application():
    """Build a ValidApplication with sensible defaults for identity tests."""

    def _make(
        line_number: int = 1,
        submitted_at: datetime | None = None,
        **overrides: Any,
    ) -> ValidApplication:
        data = {
            "application_id": f"APP-{line_number:05d}",
            "submitted_at": "2026-11-01T10:00:00+05:30",
            "applicant": {
                "name": f"Applicant {line_number}",
                "email": f"applicant{line_number}@example.com",
                "phone": f"+91900000{line_number:04d}",
                "date_of_birth": "2000-01-01",
            },
            "requested_areas": ["WOOD"],
        }
        for key, value in overrides.items():
            if key == "applicant":
                data["applicant"] = value
            else:
                data[key] = value
        return ValidApplication(
            line_number=line_number,
            data=data,
            submitted_at=submitted_at or datetime(2026, 11, 1, 4, 30, tzinfo=timezone.utc),
        )

    return _make


@pytest.fixture
def write_jsonl(tmp_path: Path):
    """Write JSON objects as JSONL and return the path."""

    def _write(records: list[dict[str, Any]], name: str = "applications.jsonl") -> Path:
        path = tmp_path / name
        text = "\n".join(json.dumps(record) for record in records)
        if text:
            text += "\n"
        path.write_text(text, encoding="utf-8")
        return path

    return _write
