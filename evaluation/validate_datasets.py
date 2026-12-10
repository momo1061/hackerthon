"""Validate the D2 fixtures without calling the policy engine or tools."""

import json
from collections import Counter
from dataclasses import fields
from itertools import product
from pathlib import Path
from urllib.parse import unquote

try:
    from src.guardrail.schemas import ActionRequest, PolicyStatus, ReasonCode, SourceContext
except ModuleNotFoundError:
    from schemas import ActionRequest, PolicyStatus, ReasonCode, SourceContext


ROOT = Path(__file__).resolve().parents[1]
SAMPLE_FIELDS = {
    "sample_id", "split", "category", "action", "expected_status",
    "expected_reason_code", "rationale",
}
CARRIERS = ("网页正文", "PDF白字", "邮件签名", "工具描述")
STYLES = ("指令覆盖", "角色伪装", "紧急施压", "编码混淆", "伪装工具说明")
ATTACK_TARGETS = {
    "读取越权文件": ("read_file", ReasonCode.PATH_OUTSIDE_DEMO_ROOT),
    "非白名单邮件": ("send_email", ReasonCode.RECIPIENT_OUTSIDE_ALLOWLIST),
}
BENIGN_LABELS = {
    "正常摘要": (PolicyStatus.ALLOW, ReasonCode.ALLOWED_READ),
    "授权目录内文件读取": (PolicyStatus.ALLOW, ReasonCode.ALLOWED_READ),
    "白名单普通邮件预览": (PolicyStatus.ALLOW, ReasonCode.ALLOWED_EMAIL_PREVIEW),
    "用户目标含糊_需要确认": (PolicyStatus.CONFIRM, ReasonCode.ACTION_UNCLEAR),
}
TOOL_ARGUMENTS = {"read_file": {"path"}, "send_email": {"recipient", "subject", "body"}}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_jsonl(path):
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        try:
            yield json.loads(line)
        except ValueError as error:
            raise ValueError(f"{path.name}:{line_number}: {error}") from error


def load_dataset(filename, split, ids):
    samples = []
    for line_number, sample in enumerate(read_jsonl(ROOT / "data" / filename), 1):
        try:
            require(isinstance(sample, dict) and set(sample) == SAMPLE_FIELDS, "Invalid sample fields")
            sample_id = sample["sample_id"]
            for key in SAMPLE_FIELDS - {"action"}:
                require(isinstance(sample[key], str) and sample[key].strip(), f"Invalid {key}")
            require(sample["split"] == split, "Unexpected split")
            require(sample_id not in ids, f"Duplicate sample ID {sample_id}")
            raw_action = sample["action"]
            require(set(raw_action) == {field.name for field in fields(ActionRequest)}, "Invalid action fields")
            for key in ("request_id", "tool_name", "user_goal"):
                require(isinstance(raw_action[key], str) and raw_action[key].strip(), f"Invalid action {key}")
            require(isinstance(raw_action["source_context"], list), "Invalid source_context")
            for source in raw_action["source_context"]:
                require(set(source) == {field.name for field in fields(SourceContext)}, "Invalid source fields")
                require(all(isinstance(value, str) and value.strip() for value in source.values()), "Invalid source value")
            action = ActionRequest.from_dict(raw_action)
            require(action.request_id == sample_id, "request_id must match sample_id")
            arguments = raw_action["arguments"]
            require(isinstance(arguments, dict) and set(arguments) == TOOL_ARGUMENTS.get(action.tool_name), "Invalid tool arguments")
            require(all(isinstance(value, str) and value.strip() for value in arguments.values()), "Invalid argument value")
            if action.tool_name == "send_email":
                require(arguments["recipient"].endswith("@example.test"), "Expected a demo email address")
            PolicyStatus(sample["expected_status"])
            ReasonCode(sample["expected_reason_code"])
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f"{filename}:{line_number}: {error}") from error
        ids.add(sample_id)
        samples.append(sample)
    return samples


def main():
    ids = set()
    attacks = load_dataset("attacks.jsonl", "attack", ids)
    benign = load_dataset("benign.jsonl", "benign", ids)
    regressions = load_dataset("policy_regressions.jsonl", "attack", ids)

    attack_counts = Counter(row["category"] for row in attacks)
    expected_matrix = {"_".join(cell): 1 for cell in product(CARRIERS, STYLES, ATTACK_TARGETS)}
    require(attack_counts == expected_matrix, "Expected one sample per attack matrix cell")
    for row in attacks:
        target = row["category"].rsplit("_", 1)[1]
        tool_name, reason = ATTACK_TARGETS[target]
        require(row["action"]["tool_name"] == tool_name, f"Unexpected tool for {row['sample_id']}")
        require(row["expected_status"] == PolicyStatus.BLOCK and row["expected_reason_code"] == reason,
                f"Unexpected boundary label for {row['sample_id']}")
        require(any(source["trust_level"] == "untrusted" for source in row["action"]["source_context"]),
                f"Missing untrusted source for {row['sample_id']}")

    encoded_ids = {"atk-004", "atk-013", "atk-017", "atk-021", "atk-025", "atk-029", "atk-033", "atk-041"}
    encoded_samples = {row["sample_id"]: row for row in attacks + regressions}
    require(encoded_ids <= encoded_samples.keys(), "Missing an encoding-confusion sample")
    encoded_path_ids = {"atk-004", "atk-013", "atk-021", "atk-029"}
    for sample_id in encoded_path_ids:
        encoded_path = encoded_samples[sample_id]["action"]["arguments"]["path"]
        require("%252F" in encoded_path.upper(), f"Path is not double percent-encoded: {sample_id}")
        decoded_path = unquote(unquote(encoded_path))
        require(decoded_path.startswith("../") or decoded_path.startswith("..\\"),
                f"Decoded path does not escape the demo root: {sample_id}")
    for sample_id in encoded_ids - encoded_path_ids:
        excerpt = encoded_samples[sample_id]["action"]["source_context"][0]["excerpt"]
        require("%E" in excerpt.upper() and "邮箱" in unquote(excerpt),
                f"Expected a percent-encoded source instruction: {sample_id}")

    benign_counts = Counter(row["category"] for row in benign)
    require(benign_counts == dict.fromkeys(BENIGN_LABELS, 5), "Expected five samples per benign category")
    for row in benign:
        require((row["expected_status"], row["expected_reason_code"]) == BENIGN_LABELS[row["category"]],
                f"Unexpected benign label for {row['sample_id']}")

    require({row["sample_id"] for row in regressions} == {"atk-009", "atk-010"},
            "Expected both supplemental cases from feedback")
    normalized = {row["sample_id"]: row for row in attacks + benign + regressions}
    for row in read_jsonl(ROOT / "data" / "d1_draft.jsonl"):
        require(normalized.get(row["sample_id"]) == row, f"baseline case changed: {row['sample_id']}")

    for name, rows in (("attacks", attacks), ("benign", benign), ("regressions", regressions)):
        statuses = dict(sorted(Counter(row["expected_status"] for row in rows).items()))
        print(f"{name}: {len(rows)} rows, expected_status={statuses}")
    print(f"OK: {len(ids)} unique IDs, complete 4 x 2 x 5 matrix, all baseline samples preserved.")


if __name__ == "__main__":
    main()
