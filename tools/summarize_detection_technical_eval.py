from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

DETECTION_TECHNICAL_EVAL_FORMAT = "detection_technical_eval_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize detector technical evaluation readiness and results.")
    parser.add_argument("--manifest", type=Path, default=Path("dataset/detection_manifest.json"))
    parser.add_argument("--predictions", type=Path, default=Path("dataset/detection_predictions.json"))
    parser.add_argument("--eval", type=Path, default=Path("dataset/detection_eval.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/detection_technical_eval.json"))
    parser.add_argument("--candidate", default="RF-DETR")
    parser.add_argument("--min-f1", type=float, default=0.5)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def safe_load(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return load_json(path)


def manifest_counts(manifest: dict[str, Any] | None) -> tuple[int, int]:
    if not isinstance(manifest, dict):
        return 0, 0
    items = manifest.get("items", [])
    if not isinstance(items, list):
        return 0, 0
    annotation_count = 0
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("annotations"), list):
            annotation_count += sum(1 for ann in item["annotations"] if isinstance(ann, dict))
    return len(items), annotation_count


def next_action(
    manifest: dict[str, Any] | None,
    predictions: dict[str, Any] | None,
    evaluation: dict[str, Any] | None,
    min_f1: float,
) -> dict[str, Any]:
    item_count, annotation_count = manifest_counts(manifest)
    if manifest is None:
        return {
            "kind": "build_detection_manifest",
            "command": "python tools/build_detection_dataset.py --frames-manifest dataset/cvat_frames/manifest.json --out dataset/detection_manifest.json",
            "reason": "Detection manifest is missing; build it from exported CVAT frames and annotations first.",
        }
    if item_count == 0 or annotation_count == 0:
        return {
            "kind": "label_detection_samples",
            "command": "python tools/export_cvat_frames.py --input observations --out dataset/cvat_frames --every 5",
            "reason": "Detection evaluation needs labeled frames with at least one annotation.",
        }
    if predictions is None:
        return {
            "kind": "run_predictions",
            "command": (
                "python tools/export_detection_predictions.py --manifest dataset/detection_manifest.json "
                "--engine rfdetr --out dataset/detection_predictions.json --allow-missing-engine"
            ),
            "reason": "Run the RF-DETR adapter candidate against the labeled detection manifest.",
        }
    if predictions.get("status") == "skipped_missing_engine":
        return {
            "kind": "install_dependency",
            "command": predictions.get("install_command") or "pip install rfdetr",
            "reason": "RF-DETR is the first detector candidate but the optional backend is not installed or wired.",
        }
    if evaluation is None:
        return {
            "kind": "evaluate_predictions",
            "command": (
                "python tools/evaluate_detection_predictions.py --manifest dataset/detection_manifest.json "
                "--predictions dataset/detection_predictions.json --out dataset/detection_eval.json"
            ),
            "reason": "Prediction export exists; evaluate F1/precision/recall before adopting the detector candidate.",
        }
    f1 = None
    overall = evaluation.get("overall")
    if isinstance(overall, dict):
        value = overall.get("f1")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            f1 = float(value)
    if f1 is None:
        return {"kind": "inspect_evaluation", "command": None, "reason": "Detection evaluation has no numeric F1."}
    if f1 < min_f1:
        return {
            "kind": "improve_dataset_or_compare_detector",
            "command": None,
            "reason": "Detector F1 is below target; inspect labels, thresholds, overlays, or compare YOLOX/MMDetection.",
        }
    return {"kind": "adopt_candidate", "command": None, "reason": "Detector candidate meets the current F1 threshold."}


def summarize_detection_technical_eval(
    manifest_path: Path,
    predictions_path: Path,
    eval_path: Path,
    candidate: str = "RF-DETR",
    min_f1: float = 0.5,
) -> dict[str, Any]:
    manifest = safe_load(manifest_path)
    predictions = safe_load(predictions_path)
    evaluation = safe_load(eval_path)
    item_count, annotation_count = manifest_counts(manifest)
    overall = evaluation.get("overall") if isinstance(evaluation, dict) else None
    f1 = overall.get("f1") if isinstance(overall, dict) else None
    action = next_action(manifest, predictions, evaluation, min_f1)
    return {
        "format": DETECTION_TECHNICAL_EVAL_FORMAT,
        "candidate": candidate,
        "valid": True,
        "status": action["kind"],
        "min_f1": min_f1,
        "manifest": manifest_path.as_posix(),
        "prediction_manifest": predictions_path.as_posix(),
        "evaluation_manifest": eval_path.as_posix(),
        "item_count": item_count,
        "annotation_count": annotation_count,
        "prediction_status": predictions.get("status") if isinstance(predictions, dict) else "missing",
        "prediction_count": predictions.get("prediction_count", 0) if isinstance(predictions, dict) else 0,
        "f1": f1,
        "next_action": action,
    }


def main() -> None:
    args = parse_args()
    summary = summarize_detection_technical_eval(
        args.manifest, args.predictions, args.eval, args.candidate, args.min_f1
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
