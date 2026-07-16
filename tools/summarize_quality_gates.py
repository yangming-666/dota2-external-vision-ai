from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize offline QA gates from generated JSON reports.")
    parser.add_argument("--dataset-validation", type=Path, default=None, help="validation_summary.json.")
    parser.add_argument("--observation-summary", type=Path, default=None, help="evaluate_observations summary JSON.")
    parser.add_argument("--policy-replay", type=Path, default=None, help="replay_policy summary JSON.")
    parser.add_argument(
        "--detection-eval", type=Path, default=None, help="evaluate_detection_predictions summary JSON."
    )
    parser.add_argument("--ocr-eval", type=Path, default=None, help="evaluate_ocr_samples summary JSON.")
    parser.add_argument("--out", type=Path, default=None, help="Optional gate summary output JSON.")
    parser.add_argument("--min-hud-detected-rate", type=float, default=0.8)
    parser.add_argument("--max-high-risk-when-hud-uncertain", type=int, default=0)
    parser.add_argument("--max-policy-high-risk-actions", type=int, default=None)
    parser.add_argument("--min-detection-f1", type=float, default=0.5)
    parser.add_argument("--min-ocr-accuracy", type=float, default=0.8)
    parser.add_argument("--min-ocr-resource-accuracy", type=float, default=0.8)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def nested_get(data: dict[str, Any], keys: tuple[str, ...]) -> Any:
    current: Any = data
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def number(value: Any, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return float(value)
    return default


def integer(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    return default


def gate(name: str, passed: bool, metrics: dict[str, Any], reason: str = "") -> dict[str, Any]:
    return {"name": name, "passed": passed, "reason": reason, "metrics": metrics}


def dataset_validation_gate(path: Path) -> dict[str, Any]:
    summary = load_json(path)
    valid = summary.get("valid") is True
    return gate(
        "dataset_validation",
        valid,
        {
            "valid": valid,
            "error_count": integer(summary.get("error_count")),
            "warning_count": integer(summary.get("warning_count")),
            "image_count": integer(summary.get("image_count")),
            "annotation_count": integer(summary.get("annotation_count")),
        },
        "" if valid else "dataset validation has errors",
    )


def observation_gate(path: Path, min_hud_detected_rate: float, max_high_risk_when_uncertain: int) -> dict[str, Any]:
    summary = load_json(path)
    hud_rate = number(nested_get(summary, ("hud", "detected_rate")))
    high_risk = integer(nested_get(summary, ("actions", "high_risk_when_hud_uncertain_count")))
    passed = hud_rate >= min_hud_detected_rate and high_risk <= max_high_risk_when_uncertain
    reason = ""
    if hud_rate < min_hud_detected_rate:
        reason = "HUD detected rate below threshold"
    elif high_risk > max_high_risk_when_uncertain:
        reason = "high-risk actions occurred while HUD was uncertain"
    return gate(
        "observation_safety",
        passed,
        {
            "hud_detected_rate": hud_rate,
            "min_hud_detected_rate": min_hud_detected_rate,
            "high_risk_when_hud_uncertain_count": high_risk,
            "max_high_risk_when_hud_uncertain": max_high_risk_when_uncertain,
        },
        reason,
    )


def policy_replay_gate(path: Path, max_high_risk_actions: int | None) -> dict[str, Any]:
    summary = load_json(path)
    high_risk = integer(summary.get("high_risk_action_count"))
    changed = integer(summary.get("changed_action_count"))
    passed = True if max_high_risk_actions is None else high_risk <= max_high_risk_actions
    reason = "" if passed else "policy replay high-risk action count above threshold"
    return gate(
        "policy_replay",
        passed,
        {
            "high_risk_action_count": high_risk,
            "max_high_risk_actions": max_high_risk_actions,
            "changed_action_count": changed,
            "frame_count": integer(summary.get("frame_count")),
        },
        reason,
    )


def detection_gate(path: Path, min_detection_f1: float) -> dict[str, Any]:
    summary = load_json(path)
    f1 = number(nested_get(summary, ("overall", "f1")))
    precision = number(nested_get(summary, ("overall", "precision")))
    recall = number(nested_get(summary, ("overall", "recall")))
    passed = f1 >= min_detection_f1
    return gate(
        "detection_eval",
        passed,
        {
            "f1": f1,
            "precision": precision,
            "recall": recall,
            "min_detection_f1": min_detection_f1,
            "prediction_count": integer(summary.get("prediction_count")),
            "ground_truth_count": integer(summary.get("ground_truth_count")),
        },
        "" if passed else "detection F1 below threshold",
    )


def ocr_gate(path: Path, min_ocr_accuracy: float, min_ocr_resource_accuracy: float) -> dict[str, Any]:
    summary = load_json(path)
    accuracy = number(summary.get("accuracy"))
    resource_accuracy = number(summary.get("resource_accuracy"))
    missing = integer(summary.get("missing_prediction_count"))
    semantic_passed = resource_accuracy >= min_ocr_resource_accuracy
    exact_passed = accuracy >= min_ocr_accuracy
    passed = (exact_passed or semantic_passed) and missing == 0
    reason = ""
    if not exact_passed and not semantic_passed:
        reason = "OCR exact and resource accuracy below thresholds"
    elif missing:
        reason = "OCR predictions missing for visible samples"
    return gate(
        "ocr_eval",
        passed,
        {
            "accuracy": accuracy,
            "min_ocr_accuracy": min_ocr_accuracy,
            "resource_accuracy": resource_accuracy,
            "min_ocr_resource_accuracy": min_ocr_resource_accuracy,
            "resource_correction_count": integer(summary.get("resource_correction_count")),
            "missing_prediction_count": missing,
            "visible_sample_count": integer(summary.get("visible_sample_count")),
        },
        reason,
    )


def summarize_quality_gates(
    dataset_validation: Path | None = None,
    observation_summary: Path | None = None,
    policy_replay: Path | None = None,
    detection_eval: Path | None = None,
    ocr_eval: Path | None = None,
    min_hud_detected_rate: float = 0.8,
    max_high_risk_when_hud_uncertain: int = 0,
    max_policy_high_risk_actions: int | None = None,
    min_detection_f1: float = 0.5,
    min_ocr_accuracy: float = 0.8,
    min_ocr_resource_accuracy: float = 0.8,
) -> dict[str, Any]:
    gates: list[dict[str, Any]] = []
    missing_inputs: list[str] = []

    if dataset_validation is not None:
        gates.append(dataset_validation_gate(dataset_validation))
    else:
        missing_inputs.append("dataset_validation")
    if observation_summary is not None:
        gates.append(observation_gate(observation_summary, min_hud_detected_rate, max_high_risk_when_hud_uncertain))
    else:
        missing_inputs.append("observation_summary")
    if policy_replay is not None:
        gates.append(policy_replay_gate(policy_replay, max_policy_high_risk_actions))
    else:
        missing_inputs.append("policy_replay")
    if detection_eval is not None:
        gates.append(detection_gate(detection_eval, min_detection_f1))
    else:
        missing_inputs.append("detection_eval")
    if ocr_eval is not None:
        gates.append(ocr_gate(ocr_eval, min_ocr_accuracy, min_ocr_resource_accuracy))
    else:
        missing_inputs.append("ocr_eval")

    complete = not missing_inputs
    passed = bool(gates) and complete and all(item["passed"] for item in gates)
    failed_gate_count = sum(1 for item in gates if not item["passed"])
    return {
        "format": "quality_gates_v1",
        "status": "complete" if complete else "partial",
        "passed": passed,
        "gate_count": len(gates),
        "passed_gate_count": sum(1 for item in gates if item["passed"]),
        "failed_gate_count": failed_gate_count,
        "missing_input_count": len(missing_inputs),
        "missing_inputs": missing_inputs,
        "gates": gates,
    }


def main() -> None:
    args = parse_args()
    summary = summarize_quality_gates(
        dataset_validation=args.dataset_validation,
        observation_summary=args.observation_summary,
        policy_replay=args.policy_replay,
        detection_eval=args.detection_eval,
        ocr_eval=args.ocr_eval,
        min_hud_detected_rate=args.min_hud_detected_rate,
        max_high_risk_when_hud_uncertain=args.max_high_risk_when_hud_uncertain,
        max_policy_high_risk_actions=args.max_policy_high_risk_actions,
        min_detection_f1=args.min_detection_f1,
        min_ocr_accuracy=args.min_ocr_accuracy,
        min_ocr_resource_accuracy=args.min_ocr_resource_accuracy,
    )
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    raise SystemExit(0 if summary["passed"] else 1)


if __name__ == "__main__":
    main()
