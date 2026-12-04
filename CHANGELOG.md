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
- Phase 1 tests for malformed input, missing required fields, duplicate ids,
  changed-contact reapplications, shared family email, timestamp ties, and the
  output-folder guard.

### Notes

- `data/` remains read-only. Generated files are written only to `output/`.
- `rule_checks.csv`, `drafts.jsonl`, the review app, evaluation, and the tagged
  releases are still to come.

## [0.1.0] - TBD

The offline pipeline end-to-end milestone. This section will move here when the
`v0.1` tag is created.
