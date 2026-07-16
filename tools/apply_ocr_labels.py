from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Apply manual OCR labels from CSV/TSV to ocr_annotations.json.")
    parser.add_argument("--annotations", type=Path, default=Path("ocr_annotations.json"))
    parser.add_argument(
        "--labels", type=Path, required=True, help="CSV/TSV with field or id and expected_text columns."
    )
    parser.add_argument("--out", type=Path, default=Path("ocr_annotations.json"))
    parser.add_argument("--allow-partial", action="store_true", help="Allow visible samples to remain unlabeled.")
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def sample_id(index: int, sample: dict[str, Any]) -> str:
    field = sample.get("field")
    return f"{index:06d}_{field}" if isinstance(field, str) else f"{index:06d}"


def parse_bool(value: str, row_number: int, column: str) -> bool:
    normalized = value.strip().lower()
    if normalized in ("1", "true", "yes", "y"):
        return True
    if normalized in ("0", "false", "no", "n"):
        return False
    raise ValueError(f"row {row_number}: {column} must be a boolean value.")


def read_label_rows(path: Path) -> list[dict[str, str]]:
    text = path.read_text(encoding="utf-8-sig")
    sample = text[:2048]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t")
    except csv.Error:
        dialect = csv.excel_tab if path.suffix.lower() == ".tsv" else csv.excel
    reader = csv.DictReader(text.splitlines(), dialect=dialect)
    if reader.fieldnames is None:
        raise ValueError(f"{path} must have a header row.")
    required = {"expected_text"}
    if "field" not in reader.fieldnames and "id" not in reader.fieldnames:
        raise ValueError(f"{path} must contain either a field or id column.")
    missing = required - set(reader.fieldnames)
    if missing:
        raise ValueError(f"{path} is missing required column(s): {', '.join(sorted(missing))}.")
    return [{str(key): value for key, value in row.items() if key is not None} for row in reader]


def build_label_map(rows: list[dict[str, str]]) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    by_id: dict[str, dict[str, str]] = {}
    by_field: dict[str, dict[str, str]] = {}
    for row_number, row in enumerate(rows, start=2):
        label_id = row.get("id", "").strip()
        field = row.get("field", "").strip()
        if label_id:
            if label_id in by_id:
                raise ValueError(f"row {row_number}: duplicate id {label_id}.")
            by_id[label_id] = row
        if field:
            if field in by_field:
                raise ValueError(f"row {row_number}: duplicate field {field}.")
            by_field[field] = row
    return by_id, by_field


def apply_ocr_labels(
    annotations_path: Path,
    labels_path: Path,
    out_path: Path,
    allow_partial: bool = False,
) -> dict[str, Any]:
    annotations = load_json(annotations_path)
    samples = annotations.get("samples")
    if not isinstance(samples, list):
        raise ValueError(f"{annotations_path} must contain a samples list.")

    label_rows = read_label_rows(labels_path)
    labels_by_id, labels_by_field = build_label_map(label_rows)
    applied = 0
    missing_visible: list[str] = []
    unmatched_labels = set(labels_by_id) | set(labels_by_field)

    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise ValueError(f"samples[{index}] must be a JSON object.")
        field = sample.get("field")
        if not isinstance(field, str) or not field:
            raise ValueError(f"samples[{index}].field must be a non-empty string.")
        sid = sample_id(index, sample)
        label = labels_by_id.get(sid) or labels_by_field.get(field)
        if label is not None:
            expected_text = label.get("expected_text", "")
            if expected_text is None:
                expected_text = ""
            if not isinstance(expected_text, str):
                expected_text = str(expected_text)
            sample["expected_text"] = expected_text.strip()
            if label.get("visible", "").strip():
                sample["visible"] = parse_bool(label["visible"], index + 2, "visible")
            if sample.get("visible", True) is True and sample["expected_text"]:
                sample["needs_manual_label"] = False
            if sample.get("visible", True) is False:
                sample["needs_manual_label"] = False
            applied += 1
            unmatched_labels.discard(sid)
            unmatched_labels.discard(field)

        if sample.get("visible", True) is True:
            expected_text = sample.get("expected_text", "")
            if (
                not isinstance(expected_text, str)
                or not expected_text.strip()
                or sample.get("needs_manual_label") is True
            ):
                missing_visible.append(sid)

    if missing_visible and not allow_partial:
        raise ValueError("visible OCR samples still need labels: " + ", ".join(missing_visible))

    annotations["format"] = annotations.get("format", "ocr_annotations_v1")
    annotations["label_source"] = labels_path.as_posix()
    annotations["label_status"] = "partial" if missing_visible else "complete"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(annotations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "format": "ocr_labels_apply_v1",
        "source_annotations": annotations_path.as_posix(),
        "source_labels": labels_path.as_posix(),
        "out": out_path.as_posix(),
        "sample_count": len(samples),
        "applied_count": applied,
        "unmatched_label_count": len(unmatched_labels),
        "unmatched_labels": sorted(unmatched_labels),
        "missing_visible_count": len(missing_visible),
        "missing_visible": missing_visible,
        "label_status": annotations["label_status"],
    }


def main() -> None:
    args = parse_args()
    summary = apply_ocr_labels(args.annotations, args.labels, args.out, args.allow_partial)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
