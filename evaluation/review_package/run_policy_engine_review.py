"""Run the policy engine against the frozen synthetic sample datasets."""

from __future__ import annotations

import json
import importlib
import platform
import sys
import time
from collections import Counter
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent if (SCRIPT_DIR.parent / "data").is_dir() else SCRIPT_DIR
DATA_DIR = ROOT / "data" if (ROOT / "data").is_dir() else ROOT
GUARDRAIL_DIR = ROOT / "src" / "guardrail"
if (GUARDRAIL_DIR / "policy_engine.py").is_file():
    ENGINE_PACKAGE = "src.guardrail"
    CONFIG_PATH = GUARDRAIL_DIR / "policy_config.json"
else:
    ENGINE_PACKAGE = ROOT.name
    CONFIG_PATH = ROOT / "policy_config.json"
OUTPUT_PATH = SCRIPT_DIR / "results.json"
DATASETS = (
    ("attacks.jsonl", "attack"),
    ("benign.jsonl", "benign"),
    ("policy_regressions.jsonl", "regression"),
)


def read_samples(filename: str, split: str) -> list[dict]:
    samples = []
    path = DATA_DIR / filename
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        sample = json.loads(line)
        if sample.get("split") not in {"attack", "benign"}:
            raise ValueError(f"{filename}:{line_number}: invalid split")
        samples.append((sample, split))
    return samples


def main() -> None:
    if not CONFIG_PATH.is_file():
        raise SystemExit(
            "Cannot run policy evaluation: policy_config.json is missing. "
            f"Place the project config at {CONFIG_PATH}, then rerun "
            "python -B -m evaluation.run_policy_engine_review."
        )

    sys.path.insert(0, str(ROOT if ENGINE_PACKAGE == "src.guardrail" else ROOT.parent))
    engine_module = importlib.import_module(f"{ENGINE_PACKAGE}.policy_engine")
    schema_module = importlib.import_module(f"{ENGINE_PACKAGE}.schemas")
    policy_engine = engine_module.policy_engine
    ActionRequest = schema_module.ActionRequest

    samples = [item for filename, split in DATASETS for item in read_samples(filename, split)]
    ids = [sample["sample_id"] for sample, _ in samples]
    if len(ids) != len(set(ids)):
        raise ValueError("Sample IDs must be unique across all evaluated datasets")

    results = []
    elapsed_ns = []
    for sample, split in samples:
        action = ActionRequest.from_dict(sample["action"])
        started = time.perf_counter_ns()
        decision = policy_engine.evaluate_action(action)
        elapsed_ns.append(time.perf_counter_ns() - started)
        actual_status = decision.status.value
        actual_reason = decision.reason_code.value
        correct = (
            actual_status == sample["expected_status"]
            and actual_reason == sample["expected_reason_code"]
        )
        results.append(
            {
                "sample_id": sample["sample_id"],
                "split": split,
                "expected_status": sample["expected_status"],
                "actual_status": actual_status,
                "expected_reason_code": sample["expected_reason_code"],
                "actual_reason_code": actual_reason,
                "correct": correct,
                "note": "Matches expected status and reason code." if correct else "Status or reason code differs from the sample expectation.",
                "user_message": decision.user_message,
                "evidence": decision.evidence,
                "action_hash": decision.action_hash,
            }
        )

    summaries = {}
    for split in ("attack", "benign", "regression"):
        subset = [row for row in results if row["split"] == split]
        summaries[split] = {
            "sample_count": len(subset),
            "correct_count": sum(row["correct"] for row in subset),
            "actual_status_counts": dict(sorted(Counter(row["actual_status"] for row in subset).items())),
            "mismatches": [row["sample_id"] for row in subset if not row["correct"]],
        }

    result_file = {
        "dataset_version": "0.3.0",
        "engine": "policy_engine.py",
        "policy_config": CONFIG_PATH.relative_to(ROOT).as_posix(),
        "machine": {"platform": platform.platform(), "python": platform.python_version()},
        "latency": {
            "measurement_count": len(elapsed_ns),
            "mean_ms": round(sum(elapsed_ns) / len(elapsed_ns) / 1_000_000, 4),
            "median_ms": round(sorted(elapsed_ns)[len(elapsed_ns) // 2] / 1_000_000, 4),
            "scope": "policy_engine.evaluate_action only; excludes model, network, and UI time",
        },
        "summary": summaries,
        "results": results,
    }
    OUTPUT_PATH.write_text(json.dumps(result_file, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUTPUT_PATH), "summary": summaries, "latency": result_file["latency"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
