"""Evaluate draft quality on the labelled sample.

Runs the drafter on data/labelled_sample.jsonl and computes simple metrics.
No network is required for --offline mode.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path
from typing import Any

from .drafting.llm import LLMConfig
from .drafting.model import _normalise_draft, _safe_application, _safe_rule_checks, SYSTEM_PROMPT
from .drafting.offline import ALLOWED_TAGS, draft_one as offline_draft_one
from .drafting.llm import chat_json


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _f1(tp: int, fp: int, fn: int) -> float:
    if tp == 0:
        return 0.0
    precision = tp / (tp + fp)
    recall = tp / (tp + fn)
    return 2 * precision * recall / (precision + recall)


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = _f1(tp, fp, fn) if (tp + fp + fn) else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def evaluate_tags(samples: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> dict[str, Any]:
    per_tag: dict[str, dict[str, int]] = {tag: {"tp": 0, "fp": 0, "fn": 0} for tag in ALLOWED_TAGS}
    exact = 0
    jaccards: list[float] = []
    for sample, pred in zip(samples, predictions):
        expected = set(sample.get("expected_tags") or [])
        got = set(pred.get("suggested_tags") or [])
        if expected == got:
            exact += 1
        union = expected | got
        jaccards.append(len(expected & got) / len(union) if union else 1.0)
        for tag in ALLOWED_TAGS:
            if tag in got and tag in expected:
                per_tag[tag]["tp"] += 1
            elif tag in got and tag not in expected:
                per_tag[tag]["fp"] += 1
            elif tag not in got and tag in expected:
                per_tag[tag]["fn"] += 1

    macro_f1 = statistics.mean(_prf(**counts)["f1"] for counts in per_tag.values())
    micro_tp = sum(c["tp"] for c in per_tag.values())
    micro_fp = sum(c["fp"] for c in per_tag.values())
    micro_fn = sum(c["fn"] for c in per_tag.values())
    return {
        "exact_match_rate": exact / len(samples) if samples else 0.0,
        "mean_jaccard": statistics.mean(jaccards) if jaccards else 0.0,
        "macro_f1": macro_f1,
        "micro": _prf(micro_tp, micro_fp, micro_fn),
        "per_tag": {tag: _prf(**counts) for tag, counts in per_tag.items()},
    }


def evaluate_needs_review(samples: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> dict[str, Any]:
    tp = fp = tn = fn = 0
    for sample, pred in zip(samples, predictions):
        expected = bool(sample.get("expected_needs_review"))
        got = bool(pred.get("needs_review"))
        if got and expected:
            tp += 1
        elif got and not expected:
            fp += 1
        elif not got and not expected:
            tn += 1
        else:
            fn += 1
    metrics = _prf(tp, fp, fn)
    metrics.update({"tp": tp, "fp": fp, "tn": tn, "fn": fn, "accuracy": (tp + tn) / len(samples) if samples else 0.0})
    return metrics


def _draft_sample_offline(sample: dict[str, Any]) -> dict[str, Any]:
    app = {
        "application_id": sample.get("sample_id"),
        "applicant": {"name": "Sample"},
        "requested_areas": [],
        "experience": sample.get("experience", ""),
        "project_idea": sample.get("project_idea", ""),
    }
    draft = offline_draft_one(app, [])
    # For the raw labelled sample there are no rule checks; offline drafter may
    # flag no-tags cases. Keep as-is (conservative).
    return draft


def _draft_sample_llm(sample: dict[str, Any], config: LLMConfig) -> tuple[dict[str, Any], float, str | None]:
    app = {
        "application_id": sample.get("sample_id"),
        "applicant": {"name": "Sample"},
        "requested_areas": [],
        "experience": sample.get("experience", ""),
        "project_idea": sample.get("project_idea", ""),
        "availability": {},
        "inductions": [],
        "guardian": None,
    }
    payload = {
        "application": _safe_application(app),
        "rule_checks": [],
        "allowed_tags": ALLOWED_TAGS,
    }
    user = "Create an advisory draft for this application data. Return JSON only.\n\n" + json.dumps(payload, ensure_ascii=False)
    t0 = time.perf_counter()
    error = None
    try:
        raw, meta = chat_json(config, system=SYSTEM_PROMPT, user=user)
        draft = _normalise_draft(app, raw, [])
        draft["model"] = config.model
        draft["model_meta"] = meta
    except Exception as exc:  # noqa: BLE001
        draft = _draft_sample_offline(sample)
        draft["draft_mode"] = "offline_fallback"
        draft["model"] = config.model
        draft["notes"] = list(draft.get("notes") or []) + [f"LLM error: {exc.__class__.__name__}"]
        error = exc.__class__.__name__
    elapsed = time.perf_counter() - t0
    return draft, elapsed, error


def run_eval(samples: list[dict[str, Any]], *, mode: str, config: LLMConfig | None, runs: int) -> dict[str, Any]:
    run_results = []
    for run_index in range(runs):
        predictions = []
        latencies = []
        errors = 0
        for sample in samples:
            if mode == "offline":
                t0 = time.perf_counter()
                pred = _draft_sample_offline(sample)
                latencies.append(time.perf_counter() - t0)
            else:
                assert config is not None
                pred, elapsed, err = _draft_sample_llm(sample, config)
                latencies.append(elapsed)
                if err:
                    errors += 1
            predictions.append(pred)
        run_results.append(
            {
                "run": run_index + 1,
                "tag_metrics": evaluate_tags(samples, predictions),
                "needs_review_metrics": evaluate_needs_review(samples, predictions),
                "latency_seconds": {
                    "mean": statistics.mean(latencies),
                    "median": statistics.median(latencies),
                    "p95": sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)],
                    "min": min(latencies),
                    "max": max(latencies),
                },
                "errors": errors,
                "predictions": predictions,
            }
        )

    # Stability across runs (exact tag-set match on same sample).
    stability = None
    if len(run_results) >= 2:
        matches = 0
        total = 0
        flips = 0
        for i in range(len(samples)):
            tag_sets = [tuple(run_results[r]["predictions"][i].get("suggested_tags") or []) for r in range(len(run_results))]
            reviews = [bool(run_results[r]["predictions"][i].get("needs_review")) for r in range(len(run_results))]
            total += 1
            if len(set(tag_sets)) == 1:
                matches += 1
            if len(set(reviews)) != 1:
                flips += 1
        stability = {"runs": len(run_results), "tag_exact_match_rate": matches / total if total else 0.0, "needs_review_flip_rate": flips / total if total else 0.0}

    # Use last run as representative for summary metrics.
    last = run_results[-1]
    return {
        "mode": mode,
        "model": config.model if config else None,
        "base_url_host": (config.endpoint.split("/")[2] if config and "://" in config.endpoint else None),
        "runs": runs,
        "samples": len(samples),
        "summary": {
            "tag_metrics": last["tag_metrics"],
            "needs_review_metrics": last["needs_review_metrics"],
            "latency_seconds": last["latency_seconds"],
        },
        "stability": stability,
        "per_run": [{k: v for k, v in r.items() if k != "predictions"} for r in run_results],
    }


def render_markdown(report: dict[str, Any]) -> str:
    s = report["summary"]
    tags = s["tag_metrics"]
    nr = s["needs_review_metrics"]
    lines = []
    lines.append(f"# Evaluation ({report['mode']})")
    lines.append("")
    lines.append(f"- Model: `{report.get('model')}`")
    lines.append(f"- Samples: {report['samples']}")
    lines.append(f"- Runs: {report['runs']}")
    lines.append("")
    lines.append("## Tag metrics")
    lines.append("")
    lines.append(f"- Exact match rate: {tags['exact_match_rate']:.3f}")
    lines.append(f"- Mean Jaccard: {tags['mean_jaccard']:.3f}")
    lines.append(f"- Macro F1: {tags['macro_f1']:.3f}")
    lines.append(f"- Micro F1: {tags['micro']['f1']:.3f} (P={tags['micro']['precision']:.3f}, R={tags['micro']['recall']:.3f})")
    lines.append("")
    lines.append("## Needs-review metrics")
    lines.append("")
    lines.append(f"- Accuracy: {nr['accuracy']:.3f}")
    lines.append(f"- Precision: {nr['precision']:.3f}")
    lines.append(f"- Recall: {nr['recall']:.3f}")
    lines.append(f"- F1: {nr['f1']:.3f}")
    lines.append(f"- Confusion: TP={nr['tp']} FP={nr['fp']} TN={nr['tn']} FN={nr['fn']}")
    lines.append("")
    lines.append("## Latency (seconds)")
    lines.append("")
    lat = s["latency_seconds"]
    lines.append(f"- Mean: {lat['mean']:.3f}")
    lines.append(f"- Median: {lat['median']:.3f}")
    lines.append(f"- P95: {lat['p95']:.3f}")
    lines.append(f"- Min/Max: {lat['min']:.3f} / {lat['max']:.3f}")
    if report.get("stability"):
        st = report["stability"]
        lines.append("")
        lines.append("## Stability")
        lines.append("")
        lines.append(f"- Tag exact match across runs: {st['tag_exact_match_rate']:.3f}")
        lines.append(f"- Needs-review flip rate: {st['needs_review_flip_rate']:.3f}")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except Exception:
        pass

    parser = argparse.ArgumentParser(prog="python -m pipeline.evaluate")
    parser.add_argument("--sample", default="data/labelled_sample.jsonl")
    parser.add_argument("--output", default="output/eval_local.md")
    parser.add_argument("--json-output", default=None)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--label", default="local")
    args = parser.parse_args(argv)

    samples = _load_jsonl(Path(args.sample))
    if args.offline:
        config = None
        mode = "offline"
    else:
        config = LLMConfig.from_env()
        mode = "llm" if config else "offline"
    report = run_eval(samples, mode=mode, config=config, runs=max(1, args.runs))
    report["label"] = args.label

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_markdown(report), encoding="utf-8")
    json_out = Path(args.json_output) if args.json_output else out.with_suffix(".json")
    json_out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    print(f"Wrote {json_out}")
    print(json.dumps(report["summary"]["tag_metrics"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
