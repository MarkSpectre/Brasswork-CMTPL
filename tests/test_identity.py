"""Repeat-applicant identity and supersession rules."""

from __future__ import annotations

from datetime import datetime, timezone

from pipeline.identity import (
    dedupe,
    identity_keys,
    normalize_email,
    normalize_name,
    normalize_phone,
)


def test_normalisation_removes_zero_width_and_collapses_case():
    assert normalize_name("  ZOYA\u200b   Menon ") == "zoya menon"
    assert normalize_email(" Family@Example.NET ") == "family@example.net"


def test_phone_normalisation_keeps_last_ten_digits():
    assert normalize_phone("+91 90000-12345") == "9000012345"
    assert normalize_phone("(022) 5555 1234") == "2255551234"
    assert normalize_phone("12345") == "12345"


def test_identity_keys_include_id_and_person_keys(make_application):
    application = make_application(
        application_id="APP-1",
        applicant={
            "name": "Zoya Menon",
            "email": "zoya@example.com",
            "phone": "+919000001111",
            "date_of_birth": "2006-04-09",
        },
    )

    keys = identity_keys(application.data)

    assert "id:APP-1" in keys
    assert "name_dob:zoya menon|2006-04-09" in keys
    assert "phone_dob:9000001111|2006-04-09" in keys
    assert "email_dob:zoya@example.com|2006-04-09" in keys


def test_email_alone_is_not_a_person_key_without_dob(make_application):
    application = make_application(
        applicant={
            "name": "No Dob",
            "email": "family@example.net",
            "phone": "",
            "date_of_birth": "",
        }
    )

    keys = identity_keys(application.data)

    # Name + email is a fallback key, but the bare email is never used, so two
    # siblings with different names on one family inbox stay separate.
    assert not any(key.startswith("email_dob:") for key in keys)
    assert not any(key == "email:family@example.net" for key in keys)
    assert "name_email:no dob|family@example.net" in keys


def test_duplicate_id_keeps_latest_line(make_application):
    earlier = make_application(line_number=1, submitted_at=datetime(2026, 11, 1, tzinfo=timezone.utc))
    later = make_application(line_number=2, submitted_at=datetime(2026, 11, 2, tzinfo=timezone.utc))
    later.data["application_id"] = earlier.data["application_id"] = "APP-41327"

    current, superseded = dedupe([earlier, later])

    assert [item.line_number for item in current] == [2]
    assert len(superseded) == 1
    assert superseded[0].line_number == 1
    assert superseded[0].replaced_by == "APP-41327"


def test_same_timestamp_is_broken_by_input_line(make_application):
    moment = datetime(2026, 11, 1, tzinfo=timezone.utc)
    earlier = make_application(line_number=1, submitted_at=moment)
    later = make_application(line_number=2, submitted_at=moment)
    later.data["application_id"] = earlier.data["application_id"] = "APP-41327"

    current, superseded = dedupe([earlier, later])

    assert [item.line_number for item in current] == [2]
    assert [item.line_number for item in superseded] == [1]


def test_different_ids_same_name_and_dob_are_one_person(make_application):
    earlier = make_application(
        line_number=10,
        submitted_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        application_id="APP-76366",
        applicant={
            "name": "Zoya Menon",
            "email": "zoya.old@example.com",
            "phone": "+919000001111",
            "date_of_birth": "2006-04-09",
        },
    )
    later = make_application(
        line_number=20,
        submitted_at=datetime(2026, 11, 5, tzinfo=timezone.utc),
        application_id="APP-24485",
        applicant={
            "name": "Zoya Menon",
            "email": "zoya.new@example.com",
            "phone": "+919000002222",
            "date_of_birth": "2006-04-09",
        },
    )

    current, superseded = dedupe([earlier, later])

    assert [item.data["application_id"] for item in current] == ["APP-24485"]
    assert [(item.application_id, item.replaced_by) for item in superseded] == [
        ("APP-76366", "APP-24485")
    ]


def test_siblings_sharing_family_email_are_not_merged(make_application):
    sibling_a = make_application(
        line_number=1,
        application_id="APP-62677",
        applicant={
            "name": "Aarav Kulkarni",
            "email": "kulkarni.family@example.net",
            "phone": "+919000003333",
            "date_of_birth": "2008-02-02",
        },
    )
    sibling_b = make_application(
        line_number=2,
        application_id="APP-92817",
        applicant={
            "name": "Anaya Kulkarni",
            "email": "kulkarni.family@example.net",
            "phone": "+919000004444",
            "date_of_birth": "2010-03-03",
        },
    )

    current, superseded = dedupe([sibling_a, sibling_b])

    assert {item.data["application_id"] for item in current} == {"APP-62677", "APP-92817"}
    assert superseded == []


def test_name_plus_phone_links_when_dob_is_missing(make_application):
    earlier = make_application(
        line_number=1,
        submitted_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        application_id="APP-11111",
        applicant={
            "name": "No Dob",
            "email": "",
            "phone": "+919000005555",
            "date_of_birth": "",
        },
    )
    later = make_application(
        line_number=2,
        submitted_at=datetime(2026, 11, 3, tzinfo=timezone.utc),
        application_id="APP-22222",
        applicant={
            "name": "No DOB",
            "email": "new@example.com",
            "phone": "+919000005555",
            "date_of_birth": "",
        },
    )

    current, superseded = dedupe([earlier, later])

    assert [item.data["application_id"] for item in current] == ["APP-22222"]
    assert superseded[0].application_id == "APP-11111"


def test_unrelated_applications_are_both_current(make_application):
    first = make_application(line_number=1, application_id="APP-1")
    second = make_application(line_number=2, application_id="APP-2")

    current, superseded = dedupe([first, second])

    assert len(current) == 2
    assert superseded == []
