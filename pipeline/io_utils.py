"""Deterministic, atomic file writers used by the pipeline.

The pipeline must never leave a half-written CSV behind if a run fails. Every
writer builds the complete text first and then atomically replaces the target.
"""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence


def atomic_write_text(path: Path, text: str) -> None:
    """Write ``text`` to ``path`` atomically, creating parents if needed."""

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary_name = tempfile.mkstemp(
        dir=str(path.parent),
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
        os.replace(temporary_path, path)
    except BaseException:
        try:
            temporary_path.unlink()
        except OSError:
            pass
        raise


def write_csv(
    path: Path,
    fieldnames: Sequence[str],
    rows: Iterable[Mapping[str, Any]],
) -> None:
    """Write a UTF-8 CSV with a header and LF line endings."""

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer,
        fieldnames=list(fieldnames),
        extrasaction="raise",
        lineterminator="\n",
    )
    writer.writeheader()
    for row in rows:
        writer.writerow(dict(row))
    atomic_write_text(path, buffer.getvalue())


def write_jsonl(path: Path, records: Iterable[Mapping[str, Any]]) -> None:
    """Write one compact JSON object per line."""

    lines = [
        json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        for record in records
    ]
    text = "\n".join(lines)
    if text:
        text += "\n"
    atomic_write_text(path, text)


def write_json(path: Path, value: Any) -> None:
    """Write an indented UTF-8 JSON document."""

    text = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=False)
    atomic_write_text(path, text + "\n")
