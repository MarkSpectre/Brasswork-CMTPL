"""Validation rules for individual JSONL lines."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from pipeline.models import RejectedApplication, ValidApplication
from pipeline.validation import parse_submitted_at, read_applications, validate_line


def valid_record(**overrides):
    record = {
        "application_id": "APP-00001",
        "submitted_at": "2026-11-01T10:00:00+05:30",
        "applicant": {
            "name": "Test Applicant",
            "email": "test@example.com",
            "phone": "+919000000001",
            "date_of_birth": "2000-01-01",
        },
        "requested_areas": ["WOOD"],
    }
    record.update(overrides)
    return record


def dump(record) -> str:
    return json.dumps(record)


def test_valid_line_is_accepted():
    result = validate_line(1, dump(valid_record()))

    assert isinstance(result, ValidApplication)
    assert result.line_number == 1
    assert result.data["application_id"] == "APP-00001"


def test_phone_alone_satisfies_contact_requirement():
    record = valid_record()
    record["applicant"].pop("email")

    assert isinstance(validate_line(1, dump(record)), ValidApplication)


def test_missing_contact_is_rejected():
    record = valid_record()
    record["applicant"].pop("email")
    record["applicant"].pop("phone")

    result = validate_line(1, dump(record))

    assert isinstance(result, RejectedApplication)
    assert "contact" in result.reason


def test_missing_name_is_rejected():
    record = valid_record()
    record["applicant"]["name"] = "   "

    result = validate_line(1, dump(record))

    assert isinstance(result, RejectedApplication)
    assert "name" in result.reason


def test_missing_application_id_is_rejected():
    record = valid_record()
    record.pop("application_id")

    result = validate_line(1, dump(record))

    assert isinstance(result, RejectedApplication)
    assert "application_id" in result.reason


def test_empty_requested_areas_is_rejected():
    result = validate_line(1, dump(valid_record(requested_areas=[])))

    assert isinstance(result, RejectedApplication)
    assert "requested_areas" in result.reason


def test_non_list_requested_areas_is_rejected():
    result = validate_line(1, dump(valid_record(requested_areas="WOOD")))

    assert isinstance(result, RejectedApplication)
    assert "requested_areas" in result.reason


def test_malformed_json_is_rejected_and_id_is_recovered():
    raw = '{"application_id": "APP-40318", "applicant": {'

    result = validate_line(156, raw)

    assert isinstance(result, RejectedApplication)
    assert result.application_id == "APP-40318"
    assert "invalid JSON" in result.reason


def test_non_object_json_is_rejected():
    result = validate_line(1, '["not", "an", "object"]')

    assert isinstance(result, RejectedApplication)
    assert "not an object" in result.reason


def test_empty_line_is_rejected():
    result = validate_line(1, "   \n")

    assert isinstance(result, RejectedApplication)
    assert "empty line" in result.reason


def test_missing_submitted_at_is_accepted_and_sorts_first():
    record = valid_record()
    record.pop("submitted_at")

    result = validate_line(1, dump(record))

    assert isinstance(result, ValidApplication)
    assert result.submitted_at == datetime.min.replace(tzinfo=timezone.utc)


def test_timezone_offset_is_normalised_to_utc():
    parsed = parse_submitted_at("2026-11-01T10:00:00+05:30")

    assert parsed == datetime(2026, 11, 1, 4, 30, tzinfo=timezone.utc)


def test_zulu_timestamp_is_accepted():
    parsed = parse_submitted_at("2026-11-01T04:30:00Z")

    assert parsed == datetime(2026, 11, 1, 4, 30, tzinfo=timezone.utc)


def test_naive_timestamp_is_treated_as_utc():
    parsed = parse_submitted_at("2026-11-01T04:30:00")

    assert parsed == datetime(2026, 11, 1, 4, 30, tzinfo=timezone.utc)


def test_read_applications_keeps_going_after_a_bad_line(tmp_path, write_jsonl):
    path = write_jsonl([valid_record(), {"broken": True}])
    # Replace the second line with malformed JSON to exercise recovery.
    lines = path.read_text(encoding="utf-8").splitlines()
    lines[1] = '{"application_id": "APP-99999", "applicant": {'
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    valid, rejected = read_applications(path)

    assert len(valid) == 1
    assert len(rejected) == 1
    assert rejected[0].line_number == 2
    assert rejected[0].application_id == "APP-99999"
