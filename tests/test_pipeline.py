"""End-to-end Phase 1 pipeline tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from pipeline.config import ConfigError
from pipeline.run import run_pipeline

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REAL_DATA = PROJECT_ROOT / "data"


def record(application_id: str, name: str, submitted_at: str, **applicant) -> dict:
    applicant_data = {
        "name": name,
        "email": f"{application_id.lower()}@example.com",
        "phone": "",
        "date_of_birth": "2000-01-01",
    }
    applicant_data.update(applicant)
    return {
        "application_id": application_id,
        "submitted_at": submitted_at,
        "applicant": applicant_data,
        "requested_areas": ["WOOD"],
    }


def make_input(tmp_path: Path, records: list[dict] | None = None, raw_lines: list[str] | None = None) -> Path:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    (input_dir / "areas.json").write_text('{"areas": []}', encoding="utf-8")
    lines = raw_lines if raw_lines is not None else [json.dumps(r) for r in records or []]
    (input_dir / "applications.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return input_dir


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_pipeline_writes_all_phase_outputs(tmp_path):
    input_dir = make_input(
        tmp_path,
        [
            record("APP-1", "One", "2026-11-01T10:00:00+05:30"),
            record("APP-1", "One", "2026-11-02T10:00:00+05:30"),
            record("APP-2", "Two", "2026-11-03T10:00:00+05:30"),
        ],
    )
    output_dir = tmp_path / "output"

    result = run_pipeline(input_dir, output_dir, offline=True)

    assert result.total_lines == 3
    assert result.valid_submissions == 3
    assert result.rejected == 0
    assert result.superseded == 1
    assert result.current == 2
    assert result.rule_checks == 8  # 2 current apps * 1 area * 4 checks
    assert result.drafts == 2
    assert (output_dir / "rejected.csv").is_file()
    assert (output_dir / "superseded.csv").is_file()
    assert (output_dir / "current_applications.jsonl").is_file()
    assert (output_dir / "rule_checks.csv").is_file()
    assert (output_dir / "drafts.jsonl").is_file()
    assert (output_dir / "run_meta.json").is_file()

    assert read_csv_rows(output_dir / "superseded.csv") == [
        {"application_id": "APP-1", "replaced_by": "APP-1"}
    ]

    current = [
        json.loads(line)
        for line in (output_dir / "current_applications.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert {item["application_id"] for item in current} == {"APP-1", "APP-2"}

    meta = json.loads((output_dir / "run_meta.json").read_text(encoding="utf-8"))
    assert meta["counts"] == {
        "lines_total": 3,
        "valid_submissions": 3,
        "rejected": 0,
        "superseded": 1,
        "current": 2,
        "rule_checks": 8,
        "drafts": 2,
    }
    assert meta["phase"] == 3
    assert meta["draft_mode"] == "offline"


def test_bad_line_does_not_stop_the_run(tmp_path):
    input_dir = make_input(
        tmp_path,
        raw_lines=[
            json.dumps(record("APP-1", "One", "2026-11-01T10:00:00+05:30")),
            '{"application_id": "APP-40318", "applicant": {',
            json.dumps(record("APP-2", "Two", "2026-11-02T10:00:00+05:30")),
        ],
    )

    result = run_pipeline(input_dir, tmp_path / "output", offline=True)

    assert result.rejected == 1
    assert result.current == 2
    rejected = read_csv_rows(tmp_path / "output" / "rejected.csv")
    assert rejected[0]["line_number"] == "2"
    assert rejected[0]["application_id"] == "APP-40318"


def test_invalid_line_does_not_supersede_a_valid_one(tmp_path):
    invalid = record("APP-1", "One", "2026-11-09T10:00:00+05:30")
    invalid["requested_areas"] = []
    input_dir = make_input(
        tmp_path,
        [
            record("APP-1", "One", "2026-11-01T10:00:00+05:30"),
            invalid,
        ],
    )

    result = run_pipeline(input_dir, tmp_path / "output", offline=True)

    assert result.rejected == 1
    assert result.superseded == 0
    assert result.current == 1


def test_output_inside_input_is_refused(tmp_path):
    input_dir = make_input(tmp_path, [record("APP-1", "One", "2026-11-01T10:00:00+05:30")])

    with pytest.raises(ConfigError):
        run_pipeline(input_dir, input_dir / "output", offline=True)


def test_output_equal_to_input_is_refused(tmp_path):
    input_dir = make_input(tmp_path, [record("APP-1", "One", "2026-11-01T10:00:00+05:30")])

    with pytest.raises(ConfigError):
        run_pipeline(input_dir, input_dir, offline=True)


def test_missing_input_folder_is_refused(tmp_path):
    with pytest.raises(ConfigError):
        run_pipeline(tmp_path / "nope", tmp_path / "output", offline=True)


def test_real_data_counts_match_the_measured_result(tmp_path):
    if not (REAL_DATA / "applications.jsonl").is_file():
        pytest.skip("supplied data folder is not present")

    result = run_pipeline(REAL_DATA, tmp_path / "output", offline=True)

    assert result.total_lines == 210
    assert result.rejected == 3
    assert result.superseded == 2
    assert result.current == 205
    assert result.drafts == 205
    assert result.rule_checks > 0

    rejected = read_csv_rows(tmp_path / "output" / "rejected.csv")
    assert {row["line_number"] for row in rejected} == {"38", "116", "156"}
    assert {row["application_id"] for row in rejected} == {"APP-99744", "APP-99745", "APP-40318"}

    superseded = read_csv_rows(tmp_path / "output" / "superseded.csv")
    assert {(row["application_id"], row["replaced_by"]) for row in superseded} == {
        ("APP-41327", "APP-41327"),
        ("APP-76366", "APP-24485"),
    }

    rule_rows = read_csv_rows(tmp_path / "output" / "rule_checks.csv")
    assert len(rule_rows) == result.rule_checks
    assert {row["check"] for row in rule_rows} == {"area_open", "age", "induction", "availability"}
    assert {row["result"] for row in rule_rows}.issubset({"pass", "fail", "unclear"})

    draft_lines = (tmp_path / "output" / "drafts.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(draft_lines) == 205
    draft_ids = {json.loads(line)["application_id"] for line in draft_lines}
    current_ids = {
        json.loads(line)["application_id"]
        for line in (tmp_path / "output" / "current_applications.jsonl").read_text(encoding="utf-8").splitlines()
    }
    assert draft_ids == current_ids

