"""Read and validate every line of ``applications.jsonl``.

The data dictionary defines a required application as having an
``application_id``, an applicant name, at least one contact method, and at least
one requested area. Everything else is optional at this stage; later rule checks
turn missing optional data into ``unclear`` results.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import RejectedApplication, ValidApplication

_ID_RE = re.compile(r'"application_id"\s*:\s*"([^"]*)"')


def _text(value: Any) -> str:
    """Return a stripped string for a scalar field, or an empty string."""

    return value.strip() if isinstance(value, str) else ""


def parse_submitted_at(value: Any) -> datetime:
    """Parse an ISO 8601 timestamp into an aware UTC datetime.

    Missing or malformed timestamps are accepted because ``submitted_at`` is not
    one of the required application fields. They sort before valid timestamps and
    are broken by input line number, which keeps supersession deterministic.
    """

    if isinstance(value, str) and value.strip():
        raw = value.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError:
            pass
        else:
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)

    return datetime.min.replace(tzinfo=timezone.utc)


def validate_line(line_number: int, raw_line: str) -> ValidApplication | RejectedApplication:
    """Validate one raw JSONL line.

    Returns either a :class:`ValidApplication` or a :class:`RejectedApplication`.
    The function never raises for bad applicant data.
    """

    stripped = raw_line.strip()
    if not stripped:
        return RejectedApplication(line_number, "", "empty line")

    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError as exc:
        match = _ID_RE.search(stripped)
        application_id = match.group(1) if match else ""
        return RejectedApplication(
            line_number,
            application_id,
            f"invalid JSON: {exc.msg} (line {exc.lineno}, column {exc.colno})",
        )

    if not isinstance(parsed, dict):
        return RejectedApplication(line_number, "", "JSON value is not an object")

    reasons: list[str] = []

    application_id = _text(parsed.get("application_id"))
    if not application_id:
        reasons.append("missing or invalid application_id")

    applicant = parsed.get("applicant")
    if not isinstance(applicant, dict):
        reasons.append("missing applicant object")
    else:
        if not _text(applicant.get("name")):
            reasons.append("missing applicant name")
        if not (_text(applicant.get("email")) or _text(applicant.get("phone"))):
            reasons.append("missing contact (email or phone)")

    requested_areas = parsed.get("requested_areas")
    if requested_areas is None:
        reasons.append("missing requested_areas")
    elif not isinstance(requested_areas, list):
        reasons.append("requested_areas must be a list")
    elif not requested_areas:
        reasons.append("requested_areas is empty")
    elif any(not isinstance(area, str) or not area.strip() for area in requested_areas):
        reasons.append("requested_areas contains an invalid area_id")

    if reasons:
        return RejectedApplication(line_number, application_id, "; ".join(reasons))

    return ValidApplication(
        line_number=line_number,
        data=parsed,
        submitted_at=parse_submitted_at(parsed.get("submitted_at")),
    )


def read_applications(
    path: Path,
) -> tuple[list[ValidApplication], list[RejectedApplication]]:
    """Validate every line of a JSONL file, preserving 1-based line numbers."""

    valid: list[ValidApplication] = []
    rejected: list[RejectedApplication] = []

    with Path(path).open("r", encoding="utf-8-sig") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            result = validate_line(line_number, raw_line)
            if isinstance(result, RejectedApplication):
                rejected.append(result)
            else:
                valid.append(result)

    return valid, rejected
