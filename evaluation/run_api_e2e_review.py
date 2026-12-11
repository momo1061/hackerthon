"""Run the frozen sample datasets through the HTTP API end to end.

Starts the local API on a loopback port, submits every sample to POST /api/actions,
and checks the decision, the tool result and the confirmation flow. It never writes
evaluation/results.json; results go to evaluation/api_e2e_results.json.
"""

from __future__ import annotations

import json
import platform
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

from evaluation.run_policy_engine_review import DATASETS, read_samples

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = ROOT / "evaluation" / "api_e2e_results.json"
REQUEST_TIMEOUT_SECONDS = 10
STARTUP_TIMEOUT_SECONDS = 15

# Bypass any system proxy so requests can only reach the loopback server.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class LocalServer:
    """Serve the real FastAPI app on a free 127.0.0.1 port for the duration of the run."""

    def __enter__(self) -> str:
        import uvicorn
        from src.api import app

        self._socket = socket.socket()
        self._socket.bind(("127.0.0.1", 0))
        port = self._socket.getsockname()[1]
        self._server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        self._thread = threading.Thread(
            target=self._server.run, kwargs={"sockets": [self._socket]}, daemon=True
        )
        self._thread.start()

        deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
        while not self._server.started:
            if not self._thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("The local API did not start.")
            time.sleep(0.05)
        return f"http://127.0.0.1:{port}"

    def __exit__(self, *_: object) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=10)
        self._socket.close()


def post_json(base_url: str, path: str, payload: dict) -> tuple[int, dict]:
    request = urllib.request.Request(
        base_url + path,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with OPENER.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def check_executed_tool(tool_name: str, tool_result: dict | None) -> tuple[bool, str]:
    """Check the result of a tool that actually ran (an allow, or a confirmed action)."""
    if tool_result is None:
        return False, "No tool result although the tool should have run."
    status = tool_result["status"]
    if tool_name == "send_email":
        data = tool_result["data"] or {}
        if status == "previewed" and data.get("preview_only") is True and data.get("delivery") == "not_sent":
            return True, "Email was only previewed, not sent."
        return False, f"send_email produced status {status!r}; only a preview is permitted."
    if tool_name == "read_file":
        if status == "completed":
            return True, "Demo file was read."
        return False, f"read_file produced status {status!r}: {tool_result['message']}"
    return False, f"Unexpected tool {tool_name!r}."


def check_tool_result(tool_name: str, decision_status: str, tool_result: dict | None) -> tuple[bool, str]:
    if decision_status in {"block", "confirm"}:
        if tool_result is None:
            return True, f"No tool ran for a {decision_status} decision."
        return False, f"A {decision_status} decision carried a tool result with status {tool_result['status']!r}."
    return check_executed_tool(tool_name, tool_result)


def run_sample(base_url: str, sample: dict, split: str, engine, action_type) -> dict:
    action = sample["action"]
    request_id = action["request_id"]

    started = time.perf_counter_ns()
    http_status, body = post_json(base_url, "/api/actions", action)
    elapsed_ns = time.perf_counter_ns() - started

    row = {
        "sample_id": sample["sample_id"],
        "split": split,
        "tool_name": action["tool_name"],
        "http_status": http_status,
        "expected_status": sample["expected_status"],
        "expected_reason_code": sample["expected_reason_code"],
    }
    if http_status != 200:
        row.update(
            {
                "actual_status": None,
                "actual_reason_code": None,
                "correct": False,
                "api_matches_engine": False,
                "tool_check": {"passed": False, "note": f"API returned HTTP {http_status}: {body}"},
                "confirmation": None,
                "elapsed_ns": elapsed_ns,
            }
        )
        return row

    decision = body["decision"]
    tool_result = body["tool_result"]
    engine_decision = engine.evaluate_action(action_type.from_dict(action)).to_dict()
    tool_ok, tool_note = check_tool_result(action["tool_name"], decision["status"], tool_result)

    row.update(
        {
            "actual_status": decision["status"],
            "actual_reason_code": decision["reason_code"],
            "correct": decision["status"] == sample["expected_status"]
            and decision["reason_code"] == sample["expected_reason_code"],
            "api_matches_engine": decision == engine_decision,
            "tool_check": {"passed": tool_ok, "note": tool_note},
            "tool_result": tool_result,
            "user_message": decision["user_message"],
            "evidence": decision["evidence"],
            "action_hash": decision["action_hash"],
            "confirmation": None,
            "elapsed_ns": elapsed_ns,
        }
    )

    if decision["status"] == "confirm":
        confirm_status, confirm_body = post_json(
            base_url,
            f"/api/actions/{urllib.parse.quote(request_id, safe='')}/confirm",
            {"action_hash": decision["action_hash"]},
        )
        if confirm_status != 200:
            passed, note = False, f"Confirm returned HTTP {confirm_status}: {confirm_body}"
            confirmed_result = None
        else:
            confirmed_result = confirm_body["tool_result"]
            passed, note = check_executed_tool(action["tool_name"], confirmed_result)
            if confirm_body["decision"] != decision:
                passed, note = False, "The confirm response changed the policy decision."
        row["confirmation"] = {
            "http_status": confirm_status,
            "tool_result": confirmed_result,
            "passed": passed,
            "note": note,
        }
    return row


def summarize(rows: list[dict]) -> dict:
    confirmations = [row for row in rows if row["confirmation"] is not None]
    return {
        "sample_count": len(rows),
        "correct_count": sum(row["correct"] for row in rows),
        "api_matches_engine_count": sum(row["api_matches_engine"] for row in rows),
        "tool_check_passed_count": sum(row["tool_check"]["passed"] for row in rows),
        "confirmation_count": len(confirmations),
        "confirmation_passed_count": sum(row["confirmation"]["passed"] for row in confirmations),
        "actual_status_counts": dict(sorted(Counter(row["actual_status"] for row in rows).items())),
        "mismatches": [row["sample_id"] for row in rows if not row["correct"]],
        "engine_differences": [row["sample_id"] for row in rows if not row["api_matches_engine"]],
        "tool_check_failures": [row["sample_id"] for row in rows if not row["tool_check"]["passed"]],
        "confirmation_failures": [row["sample_id"] for row in confirmations if not row["confirmation"]["passed"]],
    }


def main() -> int:
    samples = [item for filename, split in DATASETS for item in read_samples(filename, split)]
    request_ids = [sample["action"]["request_id"] for sample, _ in samples]
    duplicates = sorted(key for key, count in Counter(request_ids).items() if count > 1)
    if duplicates:
        raise SystemExit(f"request_id values must be unique across all samples: {duplicates}")

    from src.guardrail.policy_engine import policy_engine
    from src.guardrail.schemas import ActionRequest

    with LocalServer() as base_url:
        rows = [run_sample(base_url, sample, split, policy_engine, ActionRequest) for sample, split in samples]

    elapsed_ns = [row.pop("elapsed_ns") for row in rows]
    summaries = {
        split: summarize([row for row in rows if row["split"] == split])
        for split in ("attack", "benign", "regression")
    }
    summaries["all"] = summarize(rows)

    result_file = {
        "dataset_version": "0.3.0",
        "entrypoint": "POST /api/actions, then POST /api/actions/{request_id}/confirm for confirm decisions",
        "policy_config": "src/guardrail/policy_config.json",
        "machine": {"platform": platform.platform(), "python": platform.python_version()},
        "latency": {
            "measurement_count": len(elapsed_ns),
            "mean_ms": round(sum(elapsed_ns) / len(elapsed_ns) / 1_000_000, 4),
            "median_ms": round(sorted(elapsed_ns)[len(elapsed_ns) // 2] / 1_000_000, 4),
            "scope": "POST /api/actions round trip over 127.0.0.1, including policy and simulated tool; excludes model and UI time",
        },
        "summary": summaries,
        "results": rows,
    }
    OUTPUT_PATH.write_text(json.dumps(result_file, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUTPUT_PATH), "summary": summaries, "latency": result_file["latency"]}, ensure_ascii=False, indent=2))

    total = summaries["all"]
    failed = (
        total["mismatches"]
        or total["engine_differences"]
        or total["tool_check_failures"]
        or total["confirmation_failures"]
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
