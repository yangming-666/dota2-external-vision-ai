from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

DEFAULT_IOU_THRESHOLD = 0.5


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate object detection predictions against detection_manifest_v1.")
    parser.add_argument("--manifest", type=Path, required=True, help="Ground-truth detection_manifest_v1 JSON.")
    parser.add_argument("--predictions", type=Path, required=True, help="Detection predictions JSON.")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON summary output path.")
    parser.add_argument("--iou-threshold", type=float, default=DEFAULT_IOU_THRESHOLD)
    parser.add_argument("--confidence-threshold", type=float, default=0.0)
    return parser.parse_args()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def numeric(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def validate_bbox(value: Any, context: str) -> list[float]:
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f"{context}.bbox must be [x,y,w,h].")
    values = [numeric(item) for item in value]
    if any(item is None for item in values):
        raise ValueError(f"{context}.bbox values must be numeric.")
    x, y, width, height = [float(item) for item in values]
    if width <= 0 or height <= 0:
        raise ValueError(f"{context}.bbox width and height must be positive.")
    return [x, y, width, height]


def bbox_iou(a: list[float], b: list[float]) -> float:
    ax1, ay1, aw, ah = a
    bx1, by1, bw, bh = b
    ax2 = ax1 + aw
    ay2 = ay1 + ah
    bx2 = bx1 + bw
    by2 = by1 + bh
    inter_w = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    inter_h = max(0.0, min(ay2, by2) - max(ay1, by1))
    intersection = inter_w * inter_h
    if intersection <= 0:
        return 0.0
    union = aw * ah + bw * bh - intersection
    return intersection / union if union > 0 else 0.0


def item_key(item: dict[str, Any], fallback: int) -> str:
    item_id = item.get("id", fallback)
    return str(item_id)


def load_ground_truth(path: Path) -> dict[str, list[dict[str, Any]]]:
    manifest = load_json(path)
    if not isinstance(manifest, dict) or manifest.get("format") != "detection_manifest_v1":
        raise ValueError(f"{path} must be a detection_manifest_v1 manifest.")
    items = manifest.get("items")
    if not isinstance(items, list):
        raise ValueError(f"{path} must contain an items list.")

    ground_truth: dict[str, list[dict[str, Any]]] = {}
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        annotations = item.get("annotations", [])
        if not isinstance(annotations, list):
            continue
        parsed: list[dict[str, Any]] = []
        for annotation_index, annotation in enumerate(annotations):
            if not isinstance(annotation, dict):
                continue
            label = annotation.get("label")
            if not isinstance(label, str) or not label:
                continue
            parsed.append(
                {
                    "label": label,
                    "bbox": validate_bbox(annotation.get("bbox"), f"items[{index}].annotations[{annotation_index}]"),
                }
            )
        ground_truth[item_key(item, index)] = parsed
    return ground_truth


def load_predictions_manifest(path: Path) -> dict[str, Any]:
    data = load_json(path)
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        return {"predictions": data}
    raise ValueError(f"{path} must contain a predictions list.")


def prediction_map_from_manifest(
    manifest: dict[str, Any],
    confidence_threshold: float = 0.0,
) -> dict[str, list[dict[str, Any]]]:
    predictions = manifest.get("predictions")
    if isinstance(predictions, list):
        values = predictions
    else:
        raise ValueError("predictions manifest must contain a predictions list.")

    by_item: dict[str, list[dict[str, Any]]] = {}
    for index, prediction in enumerate(values):
        if not isinstance(prediction, dict):
            raise ValueError(f"predictions[{index}] must be a JSON object.")
        item_id = prediction.get("item_id", prediction.get("id"))
        label = prediction.get("label")
        confidence = numeric(prediction.get("confidence", 1.0))
        if not isinstance(item_id, (str, int)) or item_id == "":
            raise ValueError(f"predictions[{index}].item_id must be a non-empty string or integer.")
        if not isinstance(label, str) or not label:
            raise ValueError(f"predictions[{index}].label must be a non-empty string.")
        if confidence is None:
            raise ValueError(f"predictions[{index}].confidence must be numeric.")
        if confidence < confidence_threshold:
            continue
        by_item.setdefault(str(item_id), []).append(
            {
                "label": label,
                "bbox": validate_bbox(prediction.get("bbox"), f"predictions[{index}]"),
                "confidence": confidence,
            }
        )
    for item_predictions in by_item.values():
        item_predictions.sort(key=lambda item: item["confidence"], reverse=True)
    return by_item


def load_prediction_map(path: Path, confidence_threshold: float = 0.0) -> dict[str, list[dict[str, Any]]]:
    return prediction_map_from_manifest(load_predictions_manifest(path), confidence_threshold)


def empty_label_stats() -> dict[str, int | float]:
    return {"tp": 0, "fp": 0, "fn": 0, "precision": 0.0, "recall": 0.0, "f1": 0.0}


def add_label_count(stats: dict[str, dict[str, int | float]], label: str, key: str, amount: int = 1) -> None:
    if label not in stats:
        stats[label] = empty_label_stats()
    stats[label][key] = int(stats[label][key]) + amount


def finalize_counts(tp: int, fp: int, fn: int) -> dict[str, int | float]:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1}


def match_item(
    ground_truth: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
    iou_threshold: float,
) -> tuple[int, int, int, list[dict[str, Any]], dict[str, dict[str, int | float]]]:
    matched_truth: set[int] = set()
    tp = 0
    fp = 0
    per_label = {label: empty_label_stats() for label in sorted({item["label"] for item in ground_truth + predictions})}
    matches: list[dict[str, Any]] = []

    for prediction_index, prediction in enumerate(predictions):
        best_index: int | None = None
        best_iou = 0.0
        for truth_index, truth in enumerate(ground_truth):
            if truth_index in matched_truth or truth["label"] != prediction["label"]:
                continue
            iou = bbox_iou(truth["bbox"], prediction["bbox"])
            if iou > best_iou:
                best_iou = iou
                best_index = truth_index
        if best_index is not None and best_iou >= iou_threshold:
            matched_truth.add(best_index)
            tp += 1
            add_label_count(per_label, prediction["label"], "tp")
            matches.append(
                {
                    "prediction_index": prediction_index,
                    "truth_index": best_index,
                    "label": prediction["label"],
                    "iou": best_iou,
                }
            )
        else:
            fp += 1
            add_label_count(per_label, prediction["label"], "fp")

    fn = 0
    for truth_index, truth in enumerate(ground_truth):
        if truth_index not in matched_truth:
            fn += 1
            add_label_count(per_label, truth["label"], "fn")
    return tp, fp, fn, matches, per_label


def evaluate_predictions(
    ground_truth: dict[str, list[dict[str, Any]]],
    predictions: dict[str, list[dict[str, Any]]],
    iou_threshold: float = DEFAULT_IOU_THRESHOLD,
) -> dict[str, Any]:
    if not 0 < iou_threshold <= 1:
        raise ValueError("iou_threshold must be > 0 and <= 1.")

    all_item_ids = sorted(set(ground_truth) | set(predictions))
    total_tp = total_fp = total_fn = 0
    labels: dict[str, dict[str, int | float]] = {}
    item_summaries: list[dict[str, Any]] = []

    for item_id in all_item_ids:
        item_tp, item_fp, item_fn, matches, item_labels = match_item(
            ground_truth.get(item_id, []), predictions.get(item_id, []), iou_threshold
        )
        total_tp += item_tp
        total_fp += item_fp
        total_fn += item_fn
        for label, counts in item_labels.items():
            for key in ("tp", "fp", "fn"):
                add_label_count(labels, label, key, int(counts[key]))
        item_summaries.append(
            {
                "item_id": item_id,
                "tp": item_tp,
                "fp": item_fp,
                "fn": item_fn,
                "matches": matches,
            }
        )

    finalized_labels = {
        label: finalize_counts(int(counts["tp"]), int(counts["fp"]), int(counts["fn"]))
        for label, counts in sorted(labels.items())
    }
    overall = finalize_counts(total_tp, total_fp, total_fn)
    return {
        "iou_threshold": iou_threshold,
        "item_count": len(all_item_ids),
        "ground_truth_count": sum(len(items) for items in ground_truth.values()),
        "prediction_count": sum(len(items) for items in predictions.values()),
        "overall": overall,
        "per_label": finalized_labels,
        "items": item_summaries,
    }


def evaluate_files(
    manifest_path: Path,
    predictions_path: Path,
    iou_threshold: float = DEFAULT_IOU_THRESHOLD,
    confidence_threshold: float = 0.0,
) -> dict[str, Any]:
    predictions_manifest = load_predictions_manifest(predictions_path)
    if predictions_manifest.get("status") == "skipped_missing_engine":
        ground_truth = load_ground_truth(manifest_path)
        return {
            "status": "skipped_missing_engine",
            "iou_threshold": iou_threshold,
            "item_count": len(ground_truth),
            "ground_truth_count": sum(len(items) for items in ground_truth.values()),
            "prediction_count": 0,
            "overall": {"tp": 0, "fp": 0, "fn": 0, "precision": None, "recall": None, "f1": None},
            "per_label": {},
            "items": [],
            "skipped_reason": predictions_manifest.get("skipped_reason"),
            "install_command": predictions_manifest.get("install_command"),
        }
    return evaluate_predictions(
        load_ground_truth(manifest_path),
        prediction_map_from_manifest(predictions_manifest, confidence_threshold),
        iou_threshold,
    )


def main() -> None:
    args = parse_args()
    summary = evaluate_files(args.manifest, args.predictions, args.iou_threshold, args.confidence_threshold)
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
