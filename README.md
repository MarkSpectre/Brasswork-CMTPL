# Brasswork Makerspace review tool

A human-in-the-loop review tool for the fictional Brasswork Makerspace. The
pipeline validates applications, checks them against the makerspace rules, and
asks a language model to draft an advisory note. A staff member makes the actual
decision in the review web app.

> **AI drafts. A person decides.** Nothing in this project makes a decision about
> an applicant automatically.

## What is included

- `pipeline/` — CLI pipeline (validation, supersession, deterministic rule checks, advisory drafts)
- `webapp/` — Flask JSON API + React review UI (served by Flask)
- `output/` — generated artefacts from a real model run
- `DESIGN.md` — design rationale (how it works, model input, human role, limits)
- `AI_LOG.md` — AI tool use and concrete cases where AI was wrong/changed
- `CHANGELOG.md` — phase-by-phase changes

## Data is read-only

`data/` contains the files supplied with the task. **Never edit them by hand or
in place.** The pipeline only reads from `--input`; all generated files are
written to `--output`. The CLI refuses to use the input folder as the output
folder.

## Requirements

- Python 3.11+
- Node 20+ only if you want to rebuild the React frontend (a prebuilt bundle is included in `webapp/frontend/dist`)

Install Python dependencies:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

On macOS/Linux use `source .venv/bin/activate`.

## Run the pipeline

Offline mode (no network/model calls, deterministic drafts):

```powershell
python -m pipeline --input data --output output --offline
```

Model mode (uses `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` from the environment or `.env`):

```powershell
python -m pipeline --input data --output output
```

The pipeline writes:

| File | Contents |
|---|---|
| `output/rejected.csv` | `line_number, application_id, reason` |
| `output/superseded.csv` | `application_id, replaced_by` |
| `output/current_applications.jsonl` | Valid current applications, one object per line |
| `output/rule_checks.csv` | Deterministic `area_open/age/induction/availability` checks |
| `output/drafts.jsonl` | Advisory drafts (one per current application) |
| `output/run_meta.json` | Run counts and metadata (includes model/mode) |

## Run the review app

```powershell
python -m webapp
# open http://127.0.0.1:5000
```

The Flask app serves the built React UI from `webapp/frontend/dist` and the JSON API from `/api/*`.
Decisions are stored in SQLite (`review.db` by default, gitignored) and can be exported as CSV (`/api/export/decisions.csv`).

To rebuild the frontend (optional):

```powershell
cd webapp/frontend
npm install
npm run build
```

## Run tests

```powershell
python -m pytest -q
```

## Models used

The same OpenAI-compatible client is used for local and Gemini runs; only env vars change.

### Local model (measured first)

- Model: `qwen2.5:1.5b-instruct-q4_K_M` via Ollama
- Endpoint: `http://127.0.0.1:11434/v1` (OpenAI-compatible)
- CPU-only machine (2 cores), so latency is high; timeout set to 300s per request.
- Evaluation (30 labelled samples, 1 run): see `output/eval_local.json` / `output/eval_local.md`.

### Gemini (final model)

Configure in `.env` (or environment variables). Do **not** commit a real key.

```env
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL=<gemini-model-available-to-your-key>
LLM_API_KEY=<your-gemini-key>
```

After setting Gemini env vars, run the final pipeline and evaluation:

```powershell
python -m pipeline --input data --output output
python -m pipeline.evaluate --sample data/labelled_sample.jsonl --output output/eval_gemini.md --json-output output/eval_gemini.json --runs 1 --label gemini
```

The final `output/` in the submission should come from the Gemini/model run. `output/run_meta.json` records the model, mode, and counts for the last run.

> **Current run note:** the last recorded model run in this workspace used the local Ollama model (`qwen2.5:1.5b-instruct-q4_K_M`, see `output/run_meta.json`) because `.env` was still pointing to the local endpoint at run time. Re-run the two commands above after setting Gemini values in `.env` to produce the final Gemini `output/` and `eval_gemini.*`.

## Evaluation

- Offline baseline: `output/eval_offline.json` / `output/eval_offline.md`
- Local Ollama: `output/eval_local.json` / `output/eval_local.md`
- Gemini (after final run): `output/eval_gemini.json` / `output/eval_gemini.md`
- Comparison: `output/eval.md` (local vs Gemini, from measured JSONs)

Metrics reported: tag exact match, mean Jaccard, macro/micro F1, needs-review accuracy/precision/recall/F1, latency (mean/median/p95/min/max).

## Screen recording

A <=3 minute screen recording of the review app in use should be placed in `docs/` (or linked here).

- Recording file/link: `docs/` (add `demo.mp4` or paste a link here before submission)

## Repo / submission notes

- `data/` is read-only and unchanged.
- No API keys are committed (`.env` is gitignored; `.env.example` is provided).
- If the repo is private, invite GitHub user `Sekiro825`.
