# Changelog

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
- Phase 4: OpenAI-compatible LLM drafter (Ollama/Gemini via env vars) with
  PII-minimized prompt, strict JSON normalization, allowed-tag/evidence
  validation, and offline fallback on model errors.
- Phase 5: evaluation harness (`python -m pipeline.evaluate`) and measured
  outputs (`output/eval_offline.*`, `output/eval_local.*`).
- Phase 6: Flask API + React review UI (list/filter/detail/rule checks/AI draft
  banner/decision form/history/CSV export). Human decisions stored in SQLite
  (`review.db`), drafts remain read-only. Built frontend bundled in
  `webapp/frontend/dist`.
- Tests for validation/dedupe, rule boundaries, offline drafting safety cases,
  real-data end-to-end counts, and webapp health/meta endpoints.

### Changed

- Pipeline CLI/eval/webapp now auto-load `.env` (via python-dotenv) so
  `LLM_BASE_URL/LLM_MODEL/LLM_API_KEY` work without manual shell export.
- LLM client timeout increased to 300s for slow local CPU inference.

### Notes

- `data/` remains read-only. Generated files are written only to `output/`.
- Local model measured: `qwen2.5:1.5b-instruct-q4_K_M` (Ollama). See
  `output/eval_local.json`.
- Final Gemini run completed with `gemini-3-flash-preview` (Google AI Studio,
  OpenAI-compatible endpoint). Final `output/` and `output/eval_gemini.*` are
  from that run; comparison is in `output/eval.md`.
- Screen recording (<=3 min) to be added in `docs/` or linked from README.
