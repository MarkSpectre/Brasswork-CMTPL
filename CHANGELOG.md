# Changelog

All notable changes to this project are recorded here.

## [Unreleased]

### Added

- Phase 0: repository scaffold, Python package layout, Flask/React folder
  skeleton, pinned requirements, `.env.example`, data read-only guard, smoke-test
  scripts, and documentation skeletons.
- Phase 1: line-by-line JSONL validation, `rejected.csv`, repeat-applicant
  identity matching, `superseded.csv`, `current_applications.jsonl`, and
  `run_meta.json`.
- Phase 2: deterministic rule checks (`area_open`, `age`, `induction`,
  `availability`) with timezone-aware availability comparison and induction
  expiry boundary handling.
- Phase 3: offline advisory drafter (no network) producing `drafts.jsonl`;
  conservative flags for prompt-injection, non-English, safety/health notes, and
  missing/unclear rule checks.
- Tests for rule boundaries, offline drafting safety cases, and end-to-end real
  data output counts.

### Notes

- `data/` remains read-only. Generated files are written only to `output/`.
- Local-model drafting, evaluation, React+Flask review app, Gemini run, and
  final release are still to come.

## [0.1.0] - TBD

The offline pipeline end-to-end milestone. This section will move here when the
`v0.1` tag is created.
