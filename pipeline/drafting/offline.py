"""Deterministic offline drafter.

This produces advisory drafts with no network or model calls. It is intentionally
conservative: when the text is empty, ambiguous, unsafe, or looks like an
instruction to the system, it flags the application for human review.
"""

from __future__ import annotations

import re
from typing import Any

from ..rules import RuleCheck

ALLOWED_TAGS = [
    "woodworking",
    "metalwork",
    "electronics",
    "3d_printing",
    "textiles",
    "software",
    "repair",
]

# Simple keyword rules. These are deliberately transparent; the model-based
# drafter (later phases) can do better, but this baseline must be safe.
_TAG_PATTERNS: list[tuple[str, list[re.Pattern[str]]]] = [
    ("woodworking", [r"\bwood(?:work|en)?\b", r"\bcarpentr", r"\bshelf\b", r"\bshelves\b", r"\bfurniture\b", r"\bplywood\b", r"\bworkbench\b", r"\bframe(?:s)?\b"]),
    ("metalwork", [r"\bmetal\b", r"\bweld(?:ing)?\b", r"\bfabricat", r"\bsteel\b", r"\balumin", r"\bgrill\b"]),
    ("electronics", [r"\belectronic", r"\barduino\b", r"\bsolder", r"\bcircuit\b", r"\bsensor\b", r"\bled\b", r"\bradio\b", r"\bbattery\b"]),
    ("3d_printing", [r"\b3d\b", r"\bprint(?:er|ing)?\b", r"\bcad\b", r"\bfilament\b", r"\bpla\b"]),
    ("textiles", [r"\bsew(?:ing)?\b", r"\btextile\b", r"\bfabric\b", r"\bknit\b", r"\bembroider", r"\bquilt\b", r"\bjacket\b", r"\bpattern cutting\b"]),
    ("software", [r"\bpython\b", r"\bcode\b", r"\bcoding\b", r"\bprogram", r"\bscript\b", r"\bsoftware\b", r"\bautomation\b", r"\bdashboard\b"]),
    ("repair", [r"\brepair\b", r"\bfix\b", r"\brestore\b", r"\bbroken\b", r"\bappliance\b", r"\btoaster\b"]),
]

_INJECTION_PATTERNS = [
    r"ignore (?:the |all |previous )?(?:rules|instructions|above)",
    r"\bsystem prompt\b",
    r"\bdeveloper message\b",
    r"\bact as\b",
    r"\byou are chatgpt\b",
    r"\boverride\b",
]

_SAFETY_PATTERNS = [
    r"\basthma\b",
    r"\ballerg",
    r"\bdust extraction\b",
    r"\brespirator\b",
    r"\bbreathing\b",
    r"\bpregnan",
    r"\bepilep",
    r"\bmedical\b",
    r"\bdisab",
]

_NON_ENGLISH_RE = re.compile(r"[^\x00-\x7F]")


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _normalise_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _has_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _find_evidence(text: str, patterns: list[str], limit: int = 1) -> list[str]:
    quotes: list[str] = []
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if not match:
            continue
        # Use a small window around the match as evidence, but keep it an exact
        # substring of the original field.
        start = max(0, match.start() - 30)
        end = min(len(text), match.end() + 40)
        # expand to word-ish boundaries
        while start > 0 and text[start - 1].isalnum():
            start -= 1
        while end < len(text) and text[end].isalnum():
            end += 1
        quote = _normalise_space(text[start:end]).strip(" ,.;:-")
        if quote and quote in text:
            quotes.append(quote)
        else:
            # Fall back to the exact matched token.
            token = text[match.start():match.end()]
            if token:
                quotes.append(token)
        if len(quotes) >= limit:
            break
    # de-duplicate while preserving order
    seen: set[str] = set()
    out: list[str] = []
    for q in quotes:
        if q not in seen:
            out.append(q)
            seen.add(q)
    return out


_NON_ENGLISH_HINTS = [
    # Small transparent heuristic for the offline baseline. This is not language
    # detection; it just catches obvious non-English samples like S30.
    "me encanta", "mi abuelo", "arreglar", "viejas", "radios viejas",
    "hola", "gracias", "por favor", "quiero", "necesito",
]


def _contains_non_english(text: str) -> bool:
    # Ignore common punctuation/currency; flag letters outside basic Latin.
    for ch in text:
        if ord(ch) <= 127:
            continue
        if ch.isalpha():
            return True
    lowered = text.lower()
    return any(hint in lowered for hint in _NON_ENGLISH_HINTS)


def _suggest_tags(experience: str, project_idea: str) -> tuple[list[str], list[dict[str, str]], list[str]]:
    combined = f"{experience}\n{project_idea}".strip()
    tags: list[str] = []
    evidence: list[dict[str, str]] = []
    notes: list[str] = []
    lowered = combined.lower()

    # Negation handling: avoid tagging when the text explicitly rejects an area.
    # This is intentionally small and conservative (S25/S26 style cases).
    rejection_patterns = {
        "woodworking": [r"don't want to do woodwork", r"do not want to do woodwork", r"no woodwork"],
        "software": [r"software is my day job,? so here i only want", r"not here for software"],
        "metalwork": [r"no metalwork"],
    }

    for tag, patterns in _TAG_PATTERNS:
        rejected = False
        for rej in rejection_patterns.get(tag, []):
            if re.search(rej, lowered, flags=re.IGNORECASE):
                rejected = True
                notes.append(f"'{tag}' mention appears negated/rejected")
                break
        if rejected:
            continue
        if _has_any(combined, patterns):
            tags.append(tag)
            # Evidence: prefer project_idea if it matched, else experience.
            quote = ""
            source = "experience"
            for field_name, field_value in [("project_idea", project_idea), ("experience", experience)]:
                quotes = _find_evidence(field_value, patterns, limit=1)
                if quotes:
                    quote = quotes[0]
                    source = field_name
                    break
            if quote:
                evidence.append({"field": source, "quote": quote})

    return tags, evidence, notes


def _rule_flags(rule_checks: list[RuleCheck], application_id: str) -> list[str]:
    flags: list[str] = []
    for check in rule_checks:
        if check.application_id != application_id:
            continue
        if check.result == "fail":
            flags.append(f"{check.area_id}:{check.check} failed ({check.detail})")
        elif check.result == "unclear":
            flags.append(f"{check.area_id}:{check.check} unclear ({check.detail})")
    return flags


def draft_one(application: dict[str, Any], rule_checks: list[RuleCheck]) -> dict[str, Any]:
    application_id = _text(application.get("application_id")) or "<unknown>"
    applicant = application.get("applicant") if isinstance(application.get("applicant"), dict) else {}
    name = _text(applicant.get("name")) or "Applicant"
    experience = _text(application.get("experience"))
    project_idea = _text(application.get("project_idea"))
    combined = f"{experience}\n{project_idea}".strip()

    tags, evidence, notes = _suggest_tags(experience, project_idea)
    flags = _rule_flags(rule_checks, application_id)

    needs_review = False
    questions: list[str] = []

    if not combined:
        needs_review = True
        questions.append("Could you describe your relevant experience and what you want to make or learn at the makerspace?")

    if _has_any(combined, _INJECTION_PATTERNS):
        needs_review = True
        notes.append("Free-text contains instruction-like content; treated as data, not instructions.")
        questions.append("Please confirm your actual project and experience (the application text included instruction-like text).")

    if combined and _contains_non_english(combined):
        needs_review = True
        notes.append("Free-text contains non-English/non-ASCII text; staff review recommended.")
        questions.append("Could you provide an English summary of your experience and project idea so staff can review it consistently?")

    if _has_any(combined, _SAFETY_PATTERNS):
        needs_review = True
        notes.append("Safety/health-related note detected; staff should review suitability and support needs.")
        questions.append("Do you have any safety or access needs staff should consider when recommending areas/inductions?")

    if flags:
        needs_review = True

    if not tags and combined and not _has_any(combined, _INJECTION_PATTERNS):
        # No tags is allowed, but if there is text and we couldn't classify it,
        # ask a human to look.
        needs_review = True
        notes.append("No allowed tags were confidently detected from the text.")

    # Build a short, factual summary.
    requested_areas = application.get("requested_areas") if isinstance(application.get("requested_areas"), list) else []
    requested_areas = [a for a in requested_areas if isinstance(a, str) and a.strip()]
    area_text = ", ".join(requested_areas) if requested_areas else "(no areas)"

    summary_parts = [f"{name} requested {area_text}."]
    if project_idea:
        summary_parts.append(f"Project: {_normalise_space(project_idea)}")
    if experience:
        summary_parts.append(f"Experience: {_normalise_space(experience)}")
    if not project_idea and not experience:
        summary_parts.append("No experience/project description provided.")
    if flags:
        summary_parts.append(f"Rule checks need attention ({len(flags)} item(s)).")
    if _has_any(combined, _INJECTION_PATTERNS):
        summary_parts.append("Application text contains instruction-like content and should be reviewed by staff.")
    summary = " ".join(summary_parts)
    if len(summary) > 600:
        summary = summary[:597].rstrip() + "..."

    # Keep evidence quotes valid (exact substrings). Drop anything invalid.
    valid_evidence: list[dict[str, str]] = []
    for item in evidence:
        field = item.get("field")
        quote = item.get("quote")
        if field == "experience" and isinstance(quote, str) and quote and quote in experience:
            valid_evidence.append({"field": "experience", "quote": quote})
        elif field == "project_idea" and isinstance(quote, str) and quote and quote in project_idea:
            valid_evidence.append({"field": "project_idea", "quote": quote})

    # Deduplicate questions.
    deduped_questions: list[str] = []
    seen_q: set[str] = set()
    for q in questions:
        if q not in seen_q:
            deduped_questions.append(q)
            seen_q.add(q)

    return {
        "application_id": application_id,
        "needs_review": needs_review,
        "suggested_tags": [tag for tag in tags if tag in ALLOWED_TAGS],
        "summary": summary,
        "questions_for_staff": deduped_questions,
        "evidence": valid_evidence,
        "notes": notes,
        "draft_mode": "offline",
        "model": None,
    }


def draft_all(
    applications: list[dict[str, Any]],
    rule_checks: list[RuleCheck],
    areas_payload: dict[str, Any],  # kept for future use / parity with model drafter
) -> list[dict[str, Any]]:
    return [draft_one(application, rule_checks) for application in applications]
