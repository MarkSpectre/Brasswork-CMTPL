# Model evaluation comparison

## Runs compared

| Run | Model | Mode | Source |
|---|---|---:|---|
| Offline baseline | (none) | offline | `output/eval_offline.json` |
| Local (measured) | `qwen2.5:1.5b-instruct-q4_K_M` (Ollama, CPU) | llm | `output/eval_local.json` |
| Gemini (final) | *set in `.env` and rerun* | llm | `output/eval_gemini.json` (pending) |

## Tag metrics (30 labelled samples, 1 run)

| Metric | Offline | Local (qwen2.5:1.5b q4) | Gemini |
|---|---:|---:|---:|
| Exact match | 0.667 | 0.133 | pending |
| Mean Jaccard | 0.831 | 0.430 | pending |
| Macro F1 | 0.856 | 0.473 | pending |
| Micro F1 | 0.857 | 0.473 | pending |
| Micro precision | 0.857 | 0.330 | pending |
| Micro recall | 0.857 | 0.833 | pending |

## Needs-review metrics

| Metric | Offline | Local (qwen2.5:1.5b q4) | Gemini |
|---|---:|---:|---:|
| Accuracy | 0.467 | 0.433 | pending |
| Precision | 0.429 | 0.419 | pending |
| Recall | 1.000 | 1.000 | pending |
| F1 | 0.600 | 0.591 | pending |

## Latency (seconds per sample)

| Metric | Offline | Local (qwen2.5:1.5b q4) | Gemini |
|---|---:|---:|---:|
| Mean | 0.000 | 55.620 | pending |
| Median | 0.000 | 55.824 | pending |
| P95 | 0.000 | 84.675 | pending |
| Min / Max | 0.000 / 0.001 | 39.653 / 90.056 | pending |

## Notes

- Offline baseline is conservative and deterministic; it flags many cases for review and has no model latency.
- Local 1.5B model (CPU-only, 2-core) had high recall but low precision (over-tagging), low exact match, and very high latency. It was still useful as a measured local-model baseline.
- Gemini final run was not completed in this workspace because `.env` still pointed to the local Ollama endpoint during the last run (`output/run_meta.json` shows `llm_base_url_host=127.0.0.1:11434`, `llm_model=qwen2.5:1.5b-instruct-q4_K_M`).
- To complete the Gemini comparison:

```powershell
# set Gemini values in .env (or env vars), then:
python -m pipeline --input data --output output
python -m pipeline.evaluate --sample data/labelled_sample.jsonl --output output/eval_gemini.md --json-output output/eval_gemini.json --runs 1 --label gemini
```

After that, update this file with the Gemini numbers from `output/eval_gemini.json`.
