# Model evaluation comparison

Comparison is based on the measured JSON outputs in `output/`.

## Runs compared

| Run | Model | Mode | Source |
|---|---|---|---|
| Offline baseline | (none) | offline | `output/eval_offline.json` |
| Local (measured) | `qwen2.5:1.5b-instruct-q4_K_M` (Ollama, CPU) | llm | `output/eval_local.json` |
| Gemini (final) | `gemini-3-flash-preview` (Google AI Studio, OpenAI-compatible) | llm | `output/eval_gemini.json` |

## Tag metrics (30 labelled samples, 1 run)

| Metric | Offline | Local (qwen2.5 1.5B q4, CPU) | Gemini (gemini-3-flash-preview) |
|---|---:|---:|---:|
| Exact match | 0.833 | 0.133 | 0.800 |
| Mean Jaccard | 0.917 | 0.430 | 0.900 |
| Macro F1 | 0.941 | 0.473 | 0.931 |
| Micro F1 | 0.930 | 0.473 | 0.920 |
| Micro precision | 0.909 | 0.330 | 0.889 |
| Micro recall | 0.952 | 0.833 | 0.952 |

## Needs-review metrics

| Metric | Offline | Local (qwen2.5 1.5B q4, CPU) | Gemini (gemini-3-flash-preview) |
|---|---:|---:|---:|
| Accuracy | 1.000 | 0.133 | 0.900 |
| Precision | 1.000 | 0.133 | 0.571 |
| Recall | 1.000 | 1.000 | 1.000 |
| F1 | 1.000 | 0.235 | 0.727 |

## Latency (seconds per sample)

| Metric | Offline | Local (qwen2.5 1.5B q4, CPU) | Gemini (gemini-3-flash-preview) |
|---|---:|---:|---:|
| Mean | 0.001 | 92.601 | 0.805 |
| Median | 0.001 | 94.370 | 0.154 |
| P95 | 0.001 | 108.432 | 3.473 |
| Min / Max | 0.000 / 0.007 | 50.045 / 125.959 | 0.133 / 3.557 |

## Takeaways

- **Offline baseline** is deterministic and fast. On this small labelled set it scores strongly because the rules/keywords align with the sample labels, but it is intentionally conservative (flags ambiguous/safety/injection cases for review).
- **Local qwen2.5:1.5b (Ollama, 2-core CPU)** over-tagged (high recall, low precision), giving low exact/Jaccard/F1 and very high latency (~93s mean per sample). It was still useful as a measured local baseline and proved the end-to-end local-model path.
- **Gemini (gemini-3-flash-preview)** recovered near-offline tag quality (micro F1 0.920 vs 0.930) with much lower latency than local (~0.81s mean) and practical for the full 205-application run. Needs-review precision is moderate because the draft policy is conservative (rule fail/unclear/safety ambiguity forces review).
- The final `output/` drafts were generated with `gemini-3-flash-preview` (see `output/run_meta.json`).
