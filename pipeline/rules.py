"""Deterministic rule checks.

These checks are code, not model output. They answer only the four questions
from the problem statement: area_open, age, induction, availability.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Iterable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

CHECKS = ("area_open", "age", "induction", "availability")
RESULTS = {"pass", "fail", "unclear"}
DAY_INDEX = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
INDEX_DAY = {value: key for key, value in DAY_INDEX.items()}


@dataclass(frozen=True)
class RuleCheck:
    application_id: str
    area_id: str
    check: str
    result: str
    detail: str

    def as_row(self) -> dict[str, str]:
        return {
            "application_id": self.application_id,
            "area_id": self.area_id,
            "check": self.check,
            "result": self.result,
            "detail": self.detail,
        }


def load_areas(areas_payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    areas = areas_payload.get("areas")
    if not isinstance(areas, list):
        raise ValueError("areas.json must contain an 'areas' list")
    by_id: dict[str, dict[str, Any]] = {}
    for area in areas:
        if not isinstance(area, dict):
            continue
        area_id = area.get("area_id")
        if isinstance(area_id, str) and area_id.strip():
            by_id[area_id.strip()] = area
    return by_id


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def parse_iso_date(value: Any) -> date | None:
    raw = _text(value)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def parse_hhmm(value: Any) -> time | None:
    raw = _text(value)
    if not raw:
        return None
    try:
        parsed = datetime.strptime(raw, "%H:%M")
    except ValueError:
        return None
    return parsed.time()


def age_on(dob: date, as_of: date) -> int:
    years = as_of.year - dob.year
    if (as_of.month, as_of.day) < (dob.month, dob.day):
        years -= 1
    return years


def _guardian_present(guardian: Any) -> bool:
    if not isinstance(guardian, dict):
        return False
    name = _text(guardian.get("name"))
    contact = _text(guardian.get("email")) or _text(guardian.get("phone"))
    relationship = _text(guardian.get("relationship"))
    # Require a real person to contact; relationship is useful but not the only
    # signal in messy data.
    return bool(name and (contact or relationship))


def _as_of_date(areas_payload: dict[str, Any]) -> date:
    as_of = parse_iso_date(areas_payload.get("as_of"))
    if as_of is None:
        # The supplied data includes as_of; fall back to a fixed date rather than
        # the current wall clock so results stay reproducible.
        return date(2026, 12, 1)
    return as_of


def _slot_timezone(areas_payload: dict[str, Any]) -> str:
    tz = _text(areas_payload.get("slot_timezone"))
    return tz or "Asia/Kolkata"


def evaluate_area_open(application_id: str, area_id: str, area: dict[str, Any] | None) -> RuleCheck:
    if area is None:
        return RuleCheck(
            application_id,
            area_id,
            "area_open",
            "unclear",
            f"requested area '{area_id}' is not in areas.json",
        )

    status = _text(area.get("status")).lower()
    name = _text(area.get("name")) or area_id
    if status == "open":
        return RuleCheck(application_id, area_id, "area_open", "pass", f"{name} is open")
    if status == "closed":
        closed_until = _text(area.get("closed_until"))
        note = _text(area.get("note"))
        detail = f"{name} is closed"
        if closed_until:
            detail += f" until {closed_until}"
        if note:
            detail += f" ({note})"
        return RuleCheck(application_id, area_id, "area_open", "fail", detail)

    return RuleCheck(
        application_id,
        area_id,
        "area_open",
        "unclear",
        f"{name} has unknown status {status!r}",
    )


def evaluate_age(
    application: dict[str, Any],
    application_id: str,
    area_id: str,
    area: dict[str, Any] | None,
    as_of: date,
) -> RuleCheck:
    applicant = application.get("applicant")
    applicant = applicant if isinstance(applicant, dict) else {}
    dob = parse_iso_date(applicant.get("date_of_birth"))
    stated_age = applicant.get("stated_age")

    if area is None:
        # We can still report age parseability, but without area policy it is unclear.
        if dob is None:
            return RuleCheck(application_id, area_id, "age", "unclear", "date of birth is missing or invalid and area policy is unknown")
        return RuleCheck(application_id, area_id, "age", "unclear", f"date of birth is present but area '{area_id}' policy is unknown")

    min_age = area.get("min_age")
    guardian_below = area.get("guardian_below")
    if not isinstance(min_age, int) or not isinstance(guardian_below, int):
        return RuleCheck(application_id, area_id, "age", "unclear", "area age policy is missing or invalid")

    if dob is None:
        return RuleCheck(application_id, area_id, "age", "unclear", "date of birth is missing or invalid")

    actual_age = age_on(dob, as_of)
    notes: list[str] = [f"age {actual_age} on {as_of.isoformat()} (DOB {dob.isoformat()})"]

    if isinstance(stated_age, int) and stated_age != actual_age:
        notes.append(f"stated_age {stated_age} does not match DOB-derived age")
        mismatch = True
    else:
        mismatch = False

    if actual_age < min_age:
        notes.append(f"below minimum age {min_age} for {area_id}")
        return RuleCheck(application_id, area_id, "age", "fail", "; ".join(notes))

    guardian = application.get("guardian")
    guardian_ok = _guardian_present(guardian)
    if actual_age < guardian_below and not guardian_ok:
        notes.append(f"guardian required for under {guardian_below} but no usable guardian details")
        return RuleCheck(application_id, area_id, "age", "fail", "; ".join(notes))

    if actual_age < guardian_below:
        notes.append(f"guardian details present (required under {guardian_below})")

    if mismatch:
        # The application is usable, but the conflict needs a human look.
        return RuleCheck(application_id, area_id, "age", "unclear", "; ".join(notes))

    notes.append(f"meets age policy (min {min_age}, guardian under {guardian_below})")
    return RuleCheck(application_id, area_id, "age", "pass", "; ".join(notes))


def evaluate_induction(
    application: dict[str, Any],
    application_id: str,
    area_id: str,
    area: dict[str, Any] | None,
    as_of: date,
) -> RuleCheck:
    if area is None:
        return RuleCheck(application_id, area_id, "induction", "unclear", f"area '{area_id}' is unknown; induction requirement cannot be checked")

    required = _text(area.get("induction")) or f"IND-{area_id}"
    inductions = application.get("inductions")
    if not isinstance(inductions, list) or not inductions:
        return RuleCheck(application_id, area_id, "induction", "fail", f"no induction record for {required}")

    matching = []
    for record in inductions:
        if not isinstance(record, dict):
            continue
        code = _text(record.get("induction"))
        if code == required:
            matching.append(record)

    if not matching:
        return RuleCheck(application_id, area_id, "induction", "fail", f"no induction record for {required}")

    # If any matching record is valid, pass. If records exist but dates are bad,
    # return unclear. If all are expired/invalid in a concrete way, fail.
    saw_unclear = False
    latest_expired: date | None = None
    for record in matching:
        completed = parse_iso_date(record.get("completed_on"))
        if completed is None:
            saw_unclear = True
            continue
        expiry = completed + timedelta(days=365)
        if expiry >= as_of:
            return RuleCheck(
                application_id,
                area_id,
                "induction",
                "pass",
                f"{required} completed on {completed.isoformat()} (valid through {expiry.isoformat()})",
            )
        if latest_expired is None or completed > latest_expired:
            latest_expired = completed

    if latest_expired is not None:
        expiry = latest_expired + timedelta(days=365)
        return RuleCheck(
            application_id,
            area_id,
            "induction",
            "fail",
            f"{required} completed on {latest_expired.isoformat()} but expired on {expiry.isoformat()}",
        )

    return RuleCheck(application_id, area_id, "induction", "unclear", f"{required} record exists but completed_on is missing or invalid")


def _window_intervals(window: dict[str, Any]) -> list[tuple[int, int]] | None:
    """Return [start_minute, end_minute) intervals in a week (Mon=0)."""
    day = _text(window.get("day"))
    day_index = DAY_INDEX.get(day)
    if day_index is None:
        return None
    start_t = parse_hhmm(window.get("from"))
    end_t = parse_hhmm(window.get("to"))
    if start_t is None or end_t is None:
        return None
    start = day_index * 24 * 60 + start_t.hour * 60 + start_t.minute
    end = day_index * 24 * 60 + end_t.hour * 60 + end_t.minute
    if start == end:
        return None
    if end < start:
        # Cross-midnight: split into two intervals.
        end_of_week = 7 * 24 * 60
        return [(start, min(end + 24 * 60, end_of_week)), (0, end)]
    return [(start, end)]


def _slot_intervals(slot: Any) -> list[tuple[int, int]] | None:
    if not isinstance(slot, (list, tuple)) or len(slot) != 3:
        return None
    day, start_raw, end_raw = slot
    return _window_intervals({"day": day, "from": start_raw, "to": end_raw})


def _intervals_overlap(left: list[tuple[int, int]], right: list[tuple[int, int]]) -> bool:
    for l_start, l_end in left:
        for r_start, r_end in right:
            if l_start < r_end and r_start < l_end:
                return True
    return False


def _convert_window_to_area_tz(
    window: dict[str, Any],
    applicant_tz_name: str,
    area_tz_name: str,
) -> list[tuple[int, int]] | None | str:
    """Convert an applicant window to area-timezone week-minute intervals.

    Returns intervals, None for invalid window data, or an error string for
    unknown timezones/conversion issues.
    """
    try:
        applicant_tz = ZoneInfo(applicant_tz_name)
        area_tz = ZoneInfo(area_tz_name)
    except ZoneInfoNotFoundError as exc:
        return f"unknown timezone: {exc}"

    day = _text(window.get("day"))
    day_index = DAY_INDEX.get(day)
    if day_index is None:
        return None
    start_t = parse_hhmm(window.get("from"))
    end_t = parse_hhmm(window.get("to"))
    if start_t is None or end_t is None:
        return None

    # Use a fixed reference week (2026-11-30 is a Monday).
    reference_monday = date(2026, 11, 30)
    start_date = reference_monday + timedelta(days=day_index)
    start_dt = datetime.combine(start_date, start_t, tzinfo=applicant_tz)
    end_day_offset = day_index
    end_date = reference_monday + timedelta(days=end_day_offset)
    end_dt = datetime.combine(end_date, end_t, tzinfo=applicant_tz)
    if end_dt <= start_dt:
        end_dt = end_dt + timedelta(days=1)
    if end_dt <= start_dt:
        return None

    start_local = start_dt.astimezone(area_tz)
    end_local = end_dt.astimezone(area_tz)

    # Map to week minutes relative to the reference Monday in the area timezone.
    area_monday = datetime.combine(reference_monday, time(0, 0), tzinfo=area_tz)
    start_min = int((start_local - area_monday).total_seconds() // 60)
    end_min = int((end_local - area_monday).total_seconds() // 60)
    week = 7 * 24 * 60

    # Normalise into [0, week) where possible; keep simple split for wrap.
    def normalise(s: int, e: int) -> list[tuple[int, int]]:
        out: list[tuple[int, int]] = []
        s %= week
        e %= week
        if s == e:
            return out
        if e < s:
            out.append((s, week))
            out.append((0, e))
        else:
            out.append((s, e))
        return out

    return normalise(start_min, end_min)


def evaluate_availability(
    application: dict[str, Any],
    application_id: str,
    area_id: str,
    area: dict[str, Any] | None,
    slot_timezone: str,
) -> RuleCheck:
    availability = application.get("availability")
    if not isinstance(availability, dict):
        return RuleCheck(application_id, area_id, "availability", "unclear", "availability is missing")

    applicant_tz = _text(availability.get("timezone"))
    windows = availability.get("windows")
    notes = _text(availability.get("notes"))

    if not applicant_tz:
        detail = "availability timezone is missing"
        if notes:
            detail += f"; notes: {notes}"
        return RuleCheck(application_id, area_id, "availability", "unclear", detail)

    if not isinstance(windows, list) or not windows:
        detail = "availability windows are missing or empty"
        if notes:
            detail += f"; notes: {notes}"
        return RuleCheck(application_id, area_id, "availability", "unclear", detail)

    if area is None:
        return RuleCheck(application_id, area_id, "availability", "unclear", f"area '{area_id}' is unknown; cannot compare open slots")

    open_slots = area.get("open_slots")
    if not isinstance(open_slots, list) or not open_slots:
        return RuleCheck(application_id, area_id, "availability", "unclear", f"{area_id} has no open slots configured")

    area_intervals: list[tuple[int, int]] = []
    for slot in open_slots:
        slot_ints = _slot_intervals(slot)
        if slot_ints:
            area_intervals.extend(slot_ints)
    if not area_intervals:
        return RuleCheck(application_id, area_id, "availability", "unclear", f"{area_id} open slots are invalid")

    applicant_intervals: list[tuple[int, int]] = []
    invalid_windows: list[str] = []
    tz_errors: list[str] = []
    for window in windows:
        if not isinstance(window, dict):
            invalid_windows.append("non-object window")
            continue
        converted = _convert_window_to_area_tz(window, applicant_tz, slot_timezone)
        if isinstance(converted, str):
            tz_errors.append(converted)
            continue
        if converted is None:
            invalid_windows.append(str(window))
            continue
        applicant_intervals.extend(converted)

    if tz_errors:
        return RuleCheck(application_id, area_id, "availability", "unclear", tz_errors[0])

    if not applicant_intervals:
        detail = "no valid availability windows could be parsed"
        if invalid_windows:
            detail += f"; invalid windows: {len(invalid_windows)}"
        return RuleCheck(application_id, area_id, "availability", "unclear", detail)

    if _intervals_overlap(applicant_intervals, area_intervals):
        detail = f"at least one availability window overlaps {area_id} open slots ({slot_timezone})"
        if invalid_windows:
            detail += f"; {len(invalid_windows)} invalid window(s) ignored"
        return RuleCheck(application_id, area_id, "availability", "pass", detail)

    detail = f"no availability window overlaps {area_id} open slots ({slot_timezone})"
    if invalid_windows:
        detail += f"; {len(invalid_windows)} invalid window(s) ignored"
    return RuleCheck(application_id, area_id, "availability", "fail", detail)


def evaluate_application(
    application: dict[str, Any],
    areas_by_id: dict[str, dict[str, Any]],
    areas_payload: dict[str, Any],
) -> list[RuleCheck]:
    application_id = _text(application.get("application_id")) or "<unknown>"
    requested_areas = application.get("requested_areas")
    as_of = _as_of_date(areas_payload)
    slot_timezone = _slot_timezone(areas_payload)

    if not isinstance(requested_areas, list) or not requested_areas:
        # Should not happen after Phase 1, but keep output deterministic.
        return [
            RuleCheck(application_id, "", check, "unclear", "no requested_areas")
            for check in CHECKS
        ]

    checks: list[RuleCheck] = []
    seen: set[str] = set()
    for raw_area in requested_areas:
        area_id = _text(raw_area)
        if not area_id or area_id in seen:
            continue
        seen.add(area_id)
        area = areas_by_id.get(area_id)
        checks.append(evaluate_area_open(application_id, area_id, area))
        checks.append(evaluate_age(application, application_id, area_id, area, as_of))
        checks.append(evaluate_induction(application, application_id, area_id, area, as_of))
        checks.append(evaluate_availability(application, application_id, area_id, area, slot_timezone))
    return checks


def evaluate_all(
    applications: Iterable[dict[str, Any]],
    areas_payload: dict[str, Any],
) -> list[RuleCheck]:
    areas_by_id = load_areas(areas_payload)
    rows: list[RuleCheck] = []
    for application in applications:
        rows.extend(evaluate_application(application, areas_by_id, areas_payload))
    return rows
