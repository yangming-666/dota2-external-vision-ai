from __future__ import annotations

import argparse
import html
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.summarize_ocr_label_candidates import suspicious_text


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export an OCR label review HTML page from crops and candidates.")
    parser.add_argument("--sheet", type=Path, default=Path("dataset/ocr_label_sheet/manifest.json"))
    parser.add_argument("--candidates", nargs="+", type=Path, required=True)
    parser.add_argument("--summary", type=Path, default=Path("docs/ocr_label_candidate_summary.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/ocr_label_review.json"))
    parser.add_argument("--html-out", type=Path, default=Path("docs/ocr_label_review.html"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def rel(path: Path, base: Path) -> str:
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return Path(os.path.relpath(path, base)).as_posix()


def resolve_path(value: str, base: Path) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return base / path


def load_candidate_sets(paths: list[Path]) -> list[dict[str, Any]]:
    sets: list[dict[str, Any]] = []
    for path in paths:
        data = load_json(path)
        if data.get("format") != "ocr_label_candidates_v1":
            raise ValueError(f"{path} must be an ocr_label_candidates_v1 file.")
        mode = data.get("preprocess", {}).get("mode") if isinstance(data.get("preprocess"), dict) else "none"
        candidates = {
            str(item.get("id")): item
            for item in data.get("candidates", [])
            if isinstance(item, dict) and item.get("id") is not None
        }
        sets.append(
            {
                "source": path.as_posix(),
                "mode": mode or "none",
                "candidates": candidates,
            }
        )
    return sets


def candidate_cell(candidate: dict[str, Any] | None, html_dir: Path) -> str:
    if candidate is None:
        return ""
    text = str(candidate.get("suggested_text", ""))
    confidence = float(candidate.get("confidence", 0.0))
    suspicious = bool(suspicious_text(text))
    klass = " suspicious" if suspicious else ""
    preprocessed = candidate.get("preprocessed_crop")
    image_html = ""
    if isinstance(preprocessed, str) and preprocessed:
        image_html = f'<img src="{html.escape(rel(Path(preprocessed), html_dir))}" alt="preprocessed">'
    return (
        f'<div class="candidate{klass}">'
        f"{image_html}"
        f'<div><code>{html.escape(text)}</code></div>'
        f'<div class="confidence">{confidence:.3f}</div>'
        "</div>"
    )


def render_html(review: dict[str, Any], html_path: Path) -> str:
    html_dir = html_path.parent
    rows: list[str] = []
    candidate_modes = [item["mode"] for item in review["candidate_sets"]]
    for entry in review["entries"]:
        crop = html.escape(rel(Path(entry["crop_path"]), html_dir))
        cells = "".join(candidate_cell(entry["candidates"].get(mode), html_dir) for mode in candidate_modes)
        rows.append(
            "<tr>"
            f'<td><img class="crop" src="{crop}" alt="{html.escape(entry["field"])}"></td>'
            f'<td><code>{html.escape(entry["field"])}</code><div class="id">{html.escape(entry["id"])}</div></td>'
            f'<td><code>{html.escape(str(entry.get("expected_text", "")))}</code></td>'
            f"{cells}"
            "</tr>"
        )
    mode_headers = "".join(f"<th>{html.escape(mode)}</th>" for mode in candidate_modes)
    recommendation = review.get("recommendation", {})
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>Dota2 OCR Label Review</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; color: #1f2933; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #d9e2ec; padding: 8px; vertical-align: top; }}
    th {{ background: #f0f4f8; position: sticky; top: 0; }}
    img.crop {{ max-width: 260px; max-height: 120px; image-rendering: pixelated; background: #111; }}
    .candidate img {{ max-width: 180px; max-height: 90px; image-rendering: pixelated; background: #111; display: block; margin-bottom: 4px; }}
    .candidate.suspicious code {{ color: #b42318; font-weight: bold; }}
    .confidence, .id {{ color: #52606d; font-size: 12px; margin-top: 4px; }}
    code {{ font-size: 13px; }}
  </style>
</head>
<body>
  <h1>Dota2 OCR Label Review</h1>
  <p>Recommendation: <code>{html.escape(str(recommendation.get("action", "")))}</code>
  mode <code>{html.escape(str(recommendation.get("mode", "")))}</code></p>
  <p>{html.escape(str(recommendation.get("reason", "")))}</p>
  <table>
    <thead>
      <tr><th>Crop</th><th>Field</th><th>Current Label</th>{mode_headers}</tr>
    </thead>
    <tbody>
      {"".join(rows)}
    </tbody>
  </table>
</body>
</html>
"""


def export_ocr_label_review(
    sheet_path: Path,
    candidate_paths: list[Path],
    summary_path: Path,
    out_path: Path,
    html_path: Path,
) -> dict[str, Any]:
    sheet = load_json(sheet_path)
    if sheet.get("format") != "ocr_label_sheet_v1":
        raise ValueError(f"{sheet_path} must be an ocr_label_sheet_v1 manifest.")
    entries = sheet.get("entries")
    if not isinstance(entries, list):
        raise ValueError(f"{sheet_path} must contain entries.")
    candidate_sets = load_candidate_sets(candidate_paths)
    summary = load_json(summary_path) if summary_path.exists() else {}
    sheet_dir = sheet_path.parent

    review_entries: list[dict[str, Any]] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError(f"entries[{index}] must be a JSON object.")
        entry_id = str(entry.get("id") or f"{index:06d}")
        crop = resolve_path(str(entry.get("crop", "")), sheet_dir)
        review_entries.append(
            {
                "id": entry_id,
                "field": entry.get("field", "unknown"),
                "crop_path": crop.as_posix(),
                "expected_text": entry.get("expected_text", ""),
                "candidates": {
                    candidate_set["mode"]: candidate_set["candidates"].get(entry_id)
                    for candidate_set in candidate_sets
                },
            }
        )

    review = {
        "format": "ocr_label_review_v1",
        "valid": True,
        "source_sheet": sheet_path.as_posix(),
        "source_candidates": [path.as_posix() for path in candidate_paths],
        "source_summary": summary_path.as_posix() if summary_path.exists() else None,
        "html": html_path.as_posix(),
        "entry_count": len(review_entries),
        "candidate_sets": [
            {"source": item["source"], "mode": item["mode"], "candidate_count": len(item["candidates"])}
            for item in candidate_sets
        ],
        "recommendation": summary.get("recommendation", {}),
        "entries": review_entries,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    html_path.write_text(render_html(review, html_path), encoding="utf-8")
    return review


def main() -> None:
    args = parse_args()
    review = export_ocr_label_review(args.sheet, args.candidates, args.summary, args.out, args.html_out)
    print(f"wrote {args.out}")
    print(f"html={review['html']}")


if __name__ == "__main__":
    main()
