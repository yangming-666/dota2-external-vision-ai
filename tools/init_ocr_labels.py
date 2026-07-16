from __future__ import annotations

import argparse
import csv
import json
import shutil
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS = ["id", "field", "expected_text", "visible"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Initialize ocr_labels.csv from an exported OCR label sheet template.")
    parser.add_argument("--sheet", type=Path, default=Path("dataset/ocr_label_sheet/manifest.json"))
    parser.add_argument("--out", type=Path, default=Path("ocr_labels.csv"))
    parser.add_argument("--force", action="store_true", help="Overwrite an existing labels file.")
    parser.add_argument("--allow-empty", action="store_true", help="Allow templates with zero label rows.")
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def read_rows(path: Path) -> list[dict[str, str]]:
    text = path.read_text(encoding="utf-8-sig")
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames is None:
        raise ValueError(f"{path} must have a header row.")
    missing = [column for column in REQUIRED_COLUMNS if column not in reader.fieldnames]
    if missing:
        raise ValueError(f"{path} is missing required column(s): {', '.join(missing)}.")
    return [{str(key): value for key, value in row.items() if key is not None} for row in reader]


def resolve_template_path(sheet_path: Path, manifest: dict[str, Any]) -> Path:
    template = manifest.get("labels_template")
    if not isinstance(template, str) or not template:
        raise ValueError(f"{sheet_path} must contain labels_template.")
    template_path = Path(template)
    if template_path.is_absolute():
        return template_path
    return sheet_path.parent / template_path


def init_ocr_labels(
    sheet_path: Path,
    out_path: Path,
    *,
    force: bool = False,
    allow_empty: bool = False,
) -> dict[str, Any]:
    if not sheet_path.exists():
        raise FileNotFoundError(f"OCR label sheet manifest does not exist: {sheet_path}")
    if out_path.exists() and not force:
        rows = read_rows(out_path)
        return {
            "format": "ocr_labels_init_v1",
            "status": "exists",
            "source_sheet": sheet_path.as_posix(),
            "source_template": None,
            "out": out_path.as_posix(),
            "row_count": len(rows),
            "empty_expected_text_count": sum(1 for row in rows if not row.get("expected_text", "").strip()),
            "overwritten": False,
        }

    manifest = load_json(sheet_path)
    if manifest.get("format") != "ocr_label_sheet_v1":
        raise ValueError(f"{sheet_path} must be an ocr_label_sheet_v1 manifest.")
    template_path = resolve_template_path(sheet_path, manifest)
    if not template_path.exists():
        raise FileNotFoundError(f"OCR labels template does not exist: {template_path}")
    rows = read_rows(template_path)
    if not rows and not allow_empty:
        raise ValueError(f"{template_path} does not contain any label rows.")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(template_path, out_path)
    return {
        "format": "ocr_labels_init_v1",
        "status": "created",
        "source_sheet": sheet_path.as_posix(),
        "source_template": template_path.as_posix(),
        "out": out_path.as_posix(),
        "row_count": len(rows),
        "empty_expected_text_count": sum(1 for row in rows if not row.get("expected_text", "").strip()),
        "overwritten": force,
    }


def main() -> None:
    args = parse_args()
    summary = init_ocr_labels(args.sheet, args.out, force=args.force, allow_empty=args.allow_empty)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
