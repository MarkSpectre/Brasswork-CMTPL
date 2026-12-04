"""Identify repeat applicants and keep only the latest submission.

Email alone is deliberately not an identity key: the supplied data contains two
different siblings who share a family inbox. The keys used here combine an
application id with stable person details, and only fall back to name + contact
when a date of birth is unavailable.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from typing import Iterable

from .models import SupersededApplication, ValidApplication

_ZERO_WIDTH_RE = re.compile("[\u200b\u200c\u200d\ufeff]")


def clean_text(value: object) -> str:
    """Normalise text used for identity comparisons without changing the input."""

    if not isinstance(value, str):
        return ""
    normalised = unicodedata.normalize("NFKC", value)
    normalised = _ZERO_WIDTH_RE.sub("", normalised)
    return normalised.strip()


def normalize_name(value: object) -> str:
    return " ".join(clean_text(value).casefold().split())


def normalize_email(value: object) -> str:
    return clean_text(value).casefold()


def normalize_phone(value: object) -> str:
    digits = re.sub(r"\D", "", clean_text(value))
    return digits[-10:] if len(digits) >= 10 else digits


def normalize_dob(value: object) -> str:
    return clean_text(value)


class UnionFind:
    """Small union-find used to merge all identity keys of one person."""

    def __init__(self) -> None:
        self._parent: dict[str, str] = {}
        self._rank: dict[str, int] = {}

    def add(self, item: str) -> None:
        if item not in self._parent:
            self._parent[item] = item
            self._rank[item] = 0

    def find(self, item: str) -> str:
        parent = self._parent[item]
        if parent != item:
            self._parent[item] = self.find(parent)
        return self._parent[item]

    def union(self, left: str, right: str) -> None:
        left_root = self.find(left)
        right_root = self.find(right)
        if left_root == right_root:
            return

        left_rank = self._rank[left_root]
        right_rank = self._rank[right_root]
        if left_rank < right_rank:
            left_root, right_root = right_root, left_root
        self._parent[right_root] = left_root
        if left_rank == right_rank:
            self._rank[left_root] += 1


def identity_keys(data: dict) -> list[str]:
    """Return the stable keys that link submissions belonging to one person."""

    application_id = clean_text(data.get("application_id"))
    keys = [f"id:{application_id}"]

    applicant = data.get("applicant")
    if not isinstance(applicant, dict):
        return keys

    name = normalize_name(applicant.get("name"))
    dob = normalize_dob(applicant.get("date_of_birth"))
    phone = normalize_phone(applicant.get("phone"))
    email = normalize_email(applicant.get("email"))

    if name and dob:
        keys.append(f"name_dob:{name}|{dob}")
    if phone and dob:
        keys.append(f"phone_dob:{phone}|{dob}")
    if email and dob:
        keys.append(f"email_dob:{email}|{dob}")
    if name and phone and not dob:
        keys.append(f"name_phone:{name}|{phone}")
    if name and email and not dob:
        keys.append(f"name_email:{name}|{email}")

    return keys


def dedupe(
    applications: Iterable[ValidApplication],
) -> tuple[list[ValidApplication], list[SupersededApplication]]:
    """Return current applications and earlier submissions they replaced."""

    applications = list(applications)
    union_find = UnionFind()

    for application in applications:
        keys = identity_keys(application.data)
        for key in keys:
            union_find.add(key)
        root_key = keys[0]
        for key in keys[1:]:
            union_find.union(root_key, key)

    groups: dict[str, list[ValidApplication]] = defaultdict(list)
    for application in applications:
        root = union_find.find(identity_keys(application.data)[0])
        groups[root].append(application)

    current: list[ValidApplication] = []
    superseded: list[SupersededApplication] = []

    for group in groups.values():
        # submitted_at is always timezone-aware UTC; line number is the stable
        # tie-breaker for identical timestamps.
        group.sort(key=lambda application: (application.submitted_at, application.line_number))
        latest = group[-1]
        current.append(latest)
        for earlier in group[:-1]:
            superseded.append(
                SupersededApplication(
                    line_number=earlier.line_number,
                    application_id=str(earlier.data.get("application_id", "")),
                    replaced_by=str(latest.data.get("application_id", "")),
                )
            )

    current.sort(key=lambda application: application.line_number)
    superseded.sort(key=lambda application: application.line_number)
    return current, superseded
