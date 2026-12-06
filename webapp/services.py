"""Load pipeline outputs for the review UI."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    items = []
    if not path.exists():
        return items
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            items.append(json.loads(line))
    return items


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_bundle(output_dir: Path) -> dict[str, Any]:
    output_dir = Path(output_dir)
    current = _read_jsonl(output_dir / "current_applications.jsonl")
    drafts = {d.get("application_id"): d for d in _read_jsonl(output_dir / "drafts.jsonl")}
    rule_rows = _read_csv(output_dir / "rule_checks.csv")
    rejected = _read_csv(output_dir / "rejected.csv")
    superseded = _read_csv(output_dir / "superseded.csv")
    run_meta = _read_json(output_dir / "run_meta.json") if (output_dir / "run_meta.json").exists() else {}

    rules_by_app: dict[str, list[dict[str, str]]] = {}
    for row in rule_rows:
        rules_by_app.setdefault(row.get("application_id", ""), []).append(row)

    applications = []
    for app in current:
        app_id = app.get("application_id")
        rules = rules_by_app.get(app_id, [])
        summary = {
            "pass": sum(1 for r in rules if r.get("result") == "pass"),
            "fail": sum(1 for r in rules if r.get("result") == "fail"),
            "unclear": sum(1 for r in rules if r.get("result") == "unclear"),
        }
        applications.append(
            {
                "application": app,
                "draft": drafts.get(app_id),
                "rule_checks": rules,
                "rule_summary": summary,
            }
        )

    return {
        "applications": applications,
        "rejected": rejected,
        "superseded": superseded,
        "run_meta": run_meta,
        "counts": {
            "current": len(applications),
            "rejected": len(rejected),
            "superseded": len(superseded),
            "drafts": len(drafts),
            "rule_checks": len(rule_rows),
        },
    }


def find_application(bundle: dict[str, Any], application_id: str) -> dict[str, Any] | None:
    for item in bundle.get("applications", []):
        if item["application"].get("application_id") == application_id:
            return item
    return None
