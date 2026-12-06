# Brasswork Makerspace review tool

A human-in-the-loop review tool for the fictional Brasswork Makerspace. The
pipeline validates applications, checks them against the makerspace rules, and
asks a language model to draft an advisory note. A staff member makes the actual
decision in the review web app.

> **AI drafts. A person decides.** Nothing in this project makes a decision about
> an applicant automatically.

## Status

Phases 0–3 are implemented (offline pipeline end-to-end).

| Phase | Status |
|---|---|
| 0. Repository scaffold | Done |
| 1. Validation, rejected lines, repeat applicants | Done |
| 2. Deterministic rule checks | Done |
| 3. Offline drafting (no network) | Done |
| 4. Local model drafting | Next |
| 5. Local model evaluation | Planned |
| 6. React + Flask review app | Done (local) |
| 7. Gemini final run and comparison | Planned |
| 8. Docs, recording, `v1.0` tag | Planned |

## Data is read-only

`data/` contains the files supplied with the task. **Never edit them by hand or
in place.** The pipeline only reads from `--input`; all generated files are
written to `--output`. The CLI refuses to use the input folder as the output
folder.

## Requirements

- Python 3.11+
- Node 20+ only for rebuilding the React frontend (the final app will serve a
  prebuilt bundle)
- Ollama for the local-model bonus

Install Python dependencies:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

On macOS/Linux use `source .venv/bin/activate`.

## Run the review app (Phase 6)

```powershell
python -m webapp
# open http://127.0.0.1:5000
```

The Flask app serves the built React UI from `webapp/frontend/dist` and the JSON API from `/api/*`.
Decisions are stored in SQLite (`review.db` by default) and can be exported as CSV.

## Run the pipeline

```powershell
python -m pipeline --input data --output output
```

Offline mode uses no network/model calls and produces deterministic drafts:

```powershell
python -m pipeline --input data --output output --offline
```

The pipeline writes:

| File | Contents |
|---|---|
| `output/rejected.csv` | `line_number, application_id, reason` |
| `output/superseded.csv` | `application_id, replaced_by` |
| `output/current_applications.jsonl` | Valid current applications, one object per line |
| `output/rule_checks.csv` | Deterministic `area_open/age/induction/availability` checks |
| `output/drafts.jsonl` | Advisory drafts (offline baseline for now) |
| `output/run_meta.json` | Run counts and metadata |

## Tests

```powershell
python -m pytest
```

## Model plan

The first model run uses a local Ollama model, so the local-model bonus and its
measurements are recorded before switching to Gemini:

1. Local: `qwen2.5:1.5b-instruct-q4_K_M` (fallback to
   `qwen2.5:3b-instruct-q4_K_M` only if the smoke test shows poor structured
   output).
2. Record tag/review metrics, run-to-run stability, and latency in
   `output/eval_local.md`.
3. Switch the same OpenAI-compatible client to Gemini through environment
   variables and run the final evaluation. The final `output/` comes from the
   Gemini run; `output/eval.md` compares both.

Environment variables (never commit a real key):

```powershell
$env:LLM_BASE_URL="http://127.0.0.1:11434/v1"
$env:LLM_MODEL="qwen2.5:1.5b-instruct-q4_K_M"
$env:LLM_API_KEY="ollama"
```

For Gemini, set `LLM_BASE_URL` to
`https://generativelanguage.googleapis.com/v1beta/openai/`, choose a model
available to your key, and set `LLM_API_KEY` to your Gemini key. See
`.env.example`.

## Folder layout

```text
data/                  read-only supplied inputs
pipeline/              CLI pipeline
webapp/                Flask API + React frontend
tests/                 pipeline and API tests
scripts/               smoke tests
output/                generated artefacts
docs/                  demo recording / notes
```

## Data handling rules used in Phase 1

- A required application has an `application_id`, an applicant name, at least one
  of email/phone, and at least one requested area. Missing required fields send
  the line to `rejected.csv`; the run continues.
- Malformed JSON does not stop the run. The application id is recovered
  best-effort with a regex for `rejected.csv`.
- Repeat applications are grouped by application id and by stable person keys:
  name + date of birth, phone + date of birth, email + date of birth, or
  name + phone/email when date of birth is missing.
- Email alone is **not** an identity key: a family inbox is shared by two
  different applicants in the supplied data.
- The latest submission wins. Equal timestamps are broken by the later input
  line. Earlier valid submissions go to `superseded.csv`.

See `DESIGN.md` for the full rationale.

## Git workflow

Work happens on feature branches and is merged through pull requests. Two
versions are tagged: `v0.1` (offline pipeline end to end) and `v1.0` (final).
See `CHANGELOG.md` for the history.

## Licence / data

The people and the makerspace are fictional. This repository is a take-home
exercise, not a production system.
