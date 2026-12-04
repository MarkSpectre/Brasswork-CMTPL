"""Paths and configuration for the CLI pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

APPLICATIONS_FILE = "applications.jsonl"
AREAS_FILE = "areas.json"
REJECTED_FILE = "rejected.csv"
SUPERSEDED_FILE = "superseded.csv"
CURRENT_APPLICATIONS_FILE = "current_applications.jsonl"
RULE_CHECKS_FILE = "rule_checks.csv"
DRAFTS_FILE = "drafts.jsonl"
RUN_META_FILE = "run_meta.json"


class ConfigError(ValueError):
    """Raised when the CLI arguments cannot be used safely."""


@dataclass(frozen=True)
class PipelineConfig:
    input_dir: Path
    output_dir: Path
    offline: bool

    @classmethod
    def create(cls, input_dir: str | Path, output_dir: str | Path, offline: bool) -> "PipelineConfig":
        input_path = Path(input_dir).expanduser().resolve()
        output_path = Path(output_dir).expanduser().resolve()

        if not input_path.is_dir():
            raise ConfigError(f"input folder does not exist: {input_path}")

        applications_path = input_path / APPLICATIONS_FILE
        if not applications_path.is_file():
            raise ConfigError(f"input folder does not contain {APPLICATIONS_FILE}: {input_path}")

        # The supplied data is read-only. Refuse an output folder that would
        # write beside or over it.
        try:
            output_path.relative_to(input_path)
        except ValueError:
            pass
        else:
            raise ConfigError("--output must not be the input folder or inside it")

        try:
            output_path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ConfigError(f"cannot create output folder {output_path}: {exc}") from exc

        return cls(input_dir=input_path, output_dir=output_path, offline=offline)

    @property
    def applications_path(self) -> Path:
        return self.input_dir / APPLICATIONS_FILE

    @property
    def areas_path(self) -> Path:
        return self.input_dir / AREAS_FILE

    @property
    def rejected_path(self) -> Path:
        return self.output_dir / REJECTED_FILE

    @property
    def superseded_path(self) -> Path:
        return self.output_dir / SUPERSEDED_FILE

    @property
    def current_applications_path(self) -> Path:
        return self.output_dir / CURRENT_APPLICATIONS_FILE

    @property
    def rule_checks_path(self) -> Path:
        return self.output_dir / RULE_CHECKS_FILE

    @property
    def drafts_path(self) -> Path:
        return self.output_dir / DRAFTS_FILE

    @property
    def run_meta_path(self) -> Path:
        return self.output_dir / RUN_META_FILE
