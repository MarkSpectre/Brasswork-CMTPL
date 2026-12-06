"""Deterministic rule checks."""

from __future__ import annotations

from pipeline.rules import evaluate_application, load_areas


AREAS_PAYLOAD = {
    "as_of": "2026-12-01",
    "slot_timezone": "Asia/Kolkata",
    "areas": [
        {
            "area_id": "WOOD",
            "name": "Woodshop",
            "min_age": 16,
            "guardian_below": 18,
            "induction": "IND-WOOD",
            "open_slots": [["Tue", "18:00", "21:00"], ["Sat", "10:00", "16:00"]],
            "status": "open",
        },
        {
            "area_id": "ELEC",
            "name": "Electronics bench",
            "min_age": 12,
            "guardian_below": 16,
            "induction": "IND-ELEC",
            "open_slots": [["Mon", "17:00", "20:00"], ["Wed", "17:00", "20:00"], ["Sun", "11:00", "15:00"]],
            "status": "open",
        },
        {
            "area_id": "LASER",
            "name": "Laser cutter",
            "min_age": 16,
            "guardian_below": 18,
            "induction": "IND-LASER",
            "open_slots": [["Fri", "17:00", "20:00"], ["Sun", "14:00", "18:00"]],
            "status": "closed",
            "closed_until": "2027-02-15",
            "note": "Closed for renovation. Not taking new people.",
        },
    ],
}
AREAS = load_areas(AREAS_PAYLOAD)


def base_app(**overrides):
    app = {
        "application_id": "APP-1",
        "applicant": {"name": "Test", "date_of_birth": "2000-01-01", "stated_age": None},
        "guardian": None,
        "requested_areas": ["WOOD"],
        "availability": {
            "timezone": "Asia/Kolkata",
            "windows": [{"day": "Tue", "from": "18:30", "to": "20:00"}],
            "notes": "",
        },
        "inductions": [{"induction": "IND-WOOD", "completed_on": "2026-01-01"}],
    }
    app.update(overrides)
    return app


def check_map(app):
    checks = evaluate_application(app, AREAS, AREAS_PAYLOAD)
    return {(c.area_id, c.check): c for c in checks}


def test_open_area_passes():
    checks = check_map(base_app())
    assert checks[("WOOD", "area_open")].result == "pass"


def test_closed_area_fails():
    checks = check_map(base_app(requested_areas=["LASER"], inductions=[{"induction": "IND-LASER", "completed_on": "2026-01-01"}]))
    c = checks[("LASER", "area_open")]
    assert c.result == "fail"
    assert "closed" in c.detail.lower()


def test_unknown_area_is_unclear():
    checks = check_map(base_app(requested_areas=["ROBOTICS"]))
    assert checks[("ROBOTICS", "area_open")].result == "unclear"
    assert checks[("ROBOTICS", "induction")].result == "unclear"
    assert checks[("ROBOTICS", "availability")].result == "unclear"


def test_age_fails_when_under_minimum():
    app = base_app(
        requested_areas=["WOOD"],
        applicant={"name": "Young", "date_of_birth": "2012-05-25"},
    )
    c = check_map(app)[("WOOD", "age")]
    assert c.result == "fail"
    assert "below minimum" in c.detail


def test_age_fails_when_guardian_missing_for_minor():
    app = base_app(
        requested_areas=["WOOD"],
        applicant={"name": "Minor", "date_of_birth": "2009-11-05"},
        guardian=None,
    )
    c = check_map(app)[("WOOD", "age")]
    assert c.result == "fail"
    assert "guardian required" in c.detail


def test_age_passes_when_guardian_present_for_minor():
    app = base_app(
        requested_areas=["ELEC"],
        applicant={"name": "Minor", "date_of_birth": "2012-01-01"},
        guardian={"name": "Parent", "phone": "+91123", "email": "", "relationship": "parent"},
        inductions=[],
        availability={"timezone": "Asia/Kolkata", "windows": [{"day": "Mon", "from": "17:00", "to": "18:00"}], "notes": ""},
    )
    c = check_map(app)[("ELEC", "age")]
    assert c.result == "pass"
    assert "guardian details present" in c.detail


def test_age_fails_and_notes_stated_age_conflict():
    # APP-45073 scenario: DOB says 15, stated_age says 19, ELEC requires guardian under 16 and none provided.
    app = base_app(
        requested_areas=["ELEC"],
        applicant={"name": "Omar", "date_of_birth": "2011-04-07", "stated_age": 19},
        availability={"timezone": "Asia/Kolkata", "windows": [{"day": "Mon", "from": "17:00", "to": "18:00"}], "notes": ""},
        inductions=[{"induction": "IND-ELEC", "completed_on": "2026-05-15"}],
    )
    c = check_map(app)[("ELEC", "age")]
    assert c.result == "fail"
    assert "guardian required" in c.detail
    assert "does not match DOB-derived age" in c.detail


def test_induction_fails_when_missing():
    app = base_app(inductions=[])
    c = check_map(app)[("WOOD", "induction")]
    assert c.result == "fail"
    assert "no induction record" in c.detail


def test_induction_passes_when_recent():
    app = base_app(inductions=[{"induction": "IND-WOOD", "completed_on": "2025-12-10"}])
    c = check_map(app)[("WOOD", "induction")]
    assert c.result == "pass"


def test_induction_fails_when_expired_boundary():
    app = base_app(inductions=[{"induction": "IND-WOOD", "completed_on": "2025-11-28"}])
    c = check_map(app)[("WOOD", "induction")]
    assert c.result == "fail"
    assert "expired" in c.detail


def test_availability_passes_on_overlap():
    checks = check_map(base_app())
    assert checks[("WOOD", "availability")].result == "pass"


def test_availability_fails_when_no_overlap():
    app = base_app(
        availability={"timezone": "Asia/Kolkata", "windows": [{"day": "Mon", "from": "10:00", "to": "11:00"}], "notes": ""},
    )
    c = check_map(app)[("WOOD", "availability")]
    assert c.result == "fail"


def test_availability_unclear_when_timezone_missing():
    app = base_app(availability={"timezone": None, "windows": [{"day": "Mon", "from": "17:00", "to": "19:00"}], "notes": ""})
    c = check_map(app)[("WOOD", "availability")]
    assert c.result == "unclear"
    assert "timezone is missing" in c.detail


def test_availability_handles_cross_midnight_window_in_other_timezone():
    # Wed 21:00-00:00 Singapore is Wed 18:30-21:30 Asia/Kolkata, which overlaps ELEC Wed 17:00-20:00.
    app = base_app(
        requested_areas=["ELEC"],
        availability={"timezone": "Asia/Singapore", "windows": [{"day": "Wed", "from": "21:00", "to": "00:00"}], "notes": ""},
        inductions=[],
    )
    c = check_map(app)[("ELEC", "availability")]
    assert c.result == "pass"
