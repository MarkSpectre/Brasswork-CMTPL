"""HTTP API for the review app."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

from flask import Blueprint, Response, current_app, jsonify, request

from .db import add_decision, all_history, history_for, latest_decisions
from .services import find_application, load_bundle

api = Blueprint("api", __name__)


def _output_dir() -> Path:
    return Path(current_app.config["OUTPUT_DIR"])


def _db_path() -> Path:
    return Path(current_app.config["REVIEW_DB"])


def _bundle() -> dict[str, Any]:
    return load_bundle(_output_dir())


@api.get("/health")
def health():
    from . import __version__

    return jsonify({"status": "ok", "version": __version__})


@api.get("/meta")
def meta():
    bundle = _bundle()
    decisions = latest_decisions(_db_path())
    payload = {
        "status": "ok",
        "output_dir": str(_output_dir()),
        "run_meta": bundle.get("run_meta"),
        "counts": bundle.get("counts"),
        "decision_count": len(decisions),
    }
    return jsonify(payload)


@api.get("/applications")
def list_applications():
    bundle = _bundle()
    decisions = latest_decisions(_db_path())
    q = (request.args.get("q") or "").strip().lower()
    decision_filter = (request.args.get("decision") or "").strip()
    needs_review = (request.args.get("needs_review") or "").strip().lower()
    area = (request.args.get("area") or "").strip()
    tag = (request.args.get("tag") or "").strip()
    rule = (request.args.get("rule") or "").strip().lower()  # fail/unclear/pass

    items = []
    for item in bundle["applications"]:
        app = item["application"]
        app_id = app.get("application_id")
        draft = item.get("draft") or {}
        decision = decisions.get(app_id)
        row = {
            "application_id": app_id,
            "name": (app.get("applicant") or {}).get("name"),
            "submitted_at": app.get("submitted_at"),
            "requested_areas": app.get("requested_areas") or [],
            "needs_review": bool(draft.get("needs_review")),
            "suggested_tags": draft.get("suggested_tags") or [],
            "rule_summary": item.get("rule_summary"),
            "decision": (decision or {}).get("decision"),
            "summary": draft.get("summary"),
        }

        if q:
            hay = " ".join(
                [
                    str(row.get("application_id") or ""),
                    str(row.get("name") or ""),
                    str(row.get("summary") or ""),
                    " ".join(row.get("suggested_tags") or []),
                ]
            ).lower()
            if q not in hay:
                continue
        if decision_filter:
            if decision_filter == "none" and row["decision"]:
                continue
            if decision_filter != "none" and row["decision"] != decision_filter:
                continue
        if needs_review in {"true", "1", "yes"} and not row["needs_review"]:
            continue
        if needs_review in {"false", "0", "no"} and row["needs_review"]:
            continue
        if area and area not in row["requested_areas"]:
            continue
        if tag and tag not in row["suggested_tags"]:
            continue
        if rule:
            if row["rule_summary"].get(rule, 0) <= 0:
                continue
        items.append(row)

    items.sort(key=lambda r: (r.get("submitted_at") or "", r.get("application_id") or ""))
    return jsonify({"items": items, "total": len(items)})


@api.get("/applications/<application_id>")
def get_application(application_id: str):
    bundle = _bundle()
    item = find_application(bundle, application_id)
    if item is None:
        return jsonify({"error": "not found"}), 404
    decisions = latest_decisions(_db_path())
    history = history_for(_db_path(), application_id)
    return jsonify(
        {
            "application": item["application"],
            "draft": item.get("draft"),
            "rule_checks": item.get("rule_checks"),
            "rule_summary": item.get("rule_summary"),
            "decision": decisions.get(application_id),
            "history": history,
        }
    )


@api.post("/applications/<application_id>/decision")
def post_decision(application_id: str):
    bundle = _bundle()
    item = find_application(bundle, application_id)
    if item is None:
        return jsonify({"error": "not found"}), 404
    body = request.get_json(silent=True) or {}
    try:
        record = add_decision(
            _db_path(),
            application_id=application_id,
            decision=str(body.get("decision") or ""),
            reason=str(body.get("reason") or ""),
            reviewer=str(body.get("reviewer") or ""),
            draft_hash="",
            draft_model=str(((item.get("draft") or {}).get("model")) or ""),
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(record), 201


@api.get("/applications/<application_id>/history")
def get_history(application_id: str):
    return jsonify({"items": history_for(_db_path(), application_id)})


@api.get("/export/decisions.csv")
def export_decisions():
    decisions = latest_decisions(_db_path())
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=["application_id", "decision", "reason", "reviewer", "draft_model", "created_at"],
    )
    writer.writeheader()
    for app_id in sorted(decisions):
        row = decisions[app_id]
        writer.writerow({k: row.get(k, "") for k in writer.fieldnames})
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=decisions.csv"},
    )


@api.get("/export/history.csv")
def export_history():
    rows = all_history(_db_path())
    output = io.StringIO()
    fieldnames = ["id", "application_id", "decision", "reason", "reviewer", "draft_model", "created_at"]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow({k: row.get(k, "") for k in fieldnames})
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=decision_history.csv"},
    )
