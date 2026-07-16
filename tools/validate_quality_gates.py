from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

QUALITY_GATES_VALIDATION_FORMAT = "quality_gates_validation_v1"
KNOWN_GATES = {"dataset_validation", "observation_safety", "policy_replay", "detection_eval", "ocr_eval"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate quality_gates_v1 summary shape and partial/complete semantics.")
    parser.add_argument("--quality-gates", type=Path, default=Path("quality_gates.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(code: str, message: str, expected: Any = None, actual: Any = None) -> dict[str, Any]:
    item: dict[str, Any] = {"severity": "error", "code": code, "message": message}
    if expected is not None:
        item["expected"] = expected
    if actual is not None:
        item["actual"] = actual
    return item


def validate_quality_gates(path: Path = Path("quality_gates.json")) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not path.exists():
        issues.append(issue("missing_quality_gates", f"{path} does not exist."))
        data: dict[str, Any] = {}
    else:
        data = load_json(path)

    if data.get("format") != "quality_gates_v1":
        issues.append(issue("invalid_quality_gates_format", "quality gates format must be quality_gates_v1."))
    status = data.get("status")
    if status not in {"partial", "complete"}:
        issues.append(issue("invalid_quality_gates_status", "status must be partial or complete.", ["partial", "complete"], status))

    gates = data.get("gates")
    if not isinstance(gates, list):
        issues.append(issue("quality_gates_gates_not_list", "gates must be a list."))
        gates = []
    missing_inputs = data.get("missing_inputs")
    if not isinstance(missing_inputs, list):
        issues.append(issue("quality_gates_missing_inputs_not_list", "missing_inputs must be a list."))
        missing_inputs = []

    gate_count = len(gates)
    passed_count = sum(1 for gate in gates if isinstance(gate, dict) and gate.get("passed") is True)
    failed_count = sum(1 for gate in gates if isinstance(gate, dict) and gate.get("passed") is False)
    if data.get("gate_count") != gate_count:
        issues.append(issue("quality_gates_gate_count_mismatch", "gate_count must match gates length.", gate_count, data.get("gate_count")))
    if data.get("passed_gate_count") != passed_count:
        issues.append(issue("quality_gates_passed_gate_count_mismatch", "passed_gate_count must match passed gates.", passed_count, data.get("passed_gate_count")))
    if data.get("failed_gate_count") != failed_count:
        issues.append(issue("quality_gates_failed_gate_count_mismatch", "failed_gate_count must match failed gates.", failed_count, data.get("failed_gate_count")))
    if data.get("missing_input_count") != len(missing_inputs):
        issues.append(issue("quality_gates_missing_input_count_mismatch", "missing_input_count must match missing_inputs length.", len(missing_inputs), data.get("missing_input_count")))

    if status == "partial" and not missing_inputs:
        issues.append(issue("quality_gates_partial_without_missing_inputs", "partial quality gates must list missing inputs."))
    if status == "complete" and missing_inputs:
        issues.append(issue("quality_gates_complete_with_missing_inputs", "complete quality gates must not list missing inputs."))
    expected_passed = bool(gates) and status == "complete" and failed_count == 0 and not missing_inputs
    if data.get("passed") is not expected_passed:
        issues.append(issue("quality_gates_passed_semantics_mismatch", "passed must require complete inputs and zero failed gates.", expected_passed, data.get("passed")))

    seen_names: set[str] = set()
    for index, gate in enumerate(gates):
        if not isinstance(gate, dict):
            issues.append(issue("quality_gate_not_object", f"gate {index} must be an object."))
            continue
        name = gate.get("name")
        if name not in KNOWN_GATES:
            issues.append(issue("quality_gate_unknown_name", "gate name is not recognized.", sorted(KNOWN_GATES), name))
        if name in seen_names:
            issues.append(issue("quality_gate_duplicate_name", "gate names must be unique.", actual=name))
        if isinstance(name, str):
            seen_names.add(name)
        if not isinstance(gate.get("passed"), bool):
            issues.append(issue("quality_gate_passed_not_bool", f"gate {name} passed must be boolean."))
        metrics = gate.get("metrics")
        if not isinstance(metrics, dict):
            issues.append(issue("quality_gate_metrics_not_object", f"gate {name} metrics must be an object."))
            continue
        if name == "ocr_eval":
            if "accuracy" not in metrics:
                issues.append(issue("ocr_gate_missing_accuracy", "ocr_eval gate must include exact accuracy."))
            if "resource_accuracy" not in metrics:
                issues.append(issue("ocr_gate_missing_resource_accuracy", "ocr_eval gate must include resource_accuracy."))

    error_count = len(issues)
    return {
        "format": QUALITY_GATES_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_quality_gates": path.as_posix(),
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_quality_gates(args.quality_gates)
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
