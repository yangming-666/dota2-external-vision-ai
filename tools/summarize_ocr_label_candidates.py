from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize OCR label candidate files across preprocessing modes.")
    parser.add_argument("candidates", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=Path("docs/ocr_label_candidate_summary.json"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def suspicious_text(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    return not all(char.isdigit() or char in {"/", ".", "+", "-"} for char in stripped)


def summarize_file(path: Path) -> dict[str, Any]:
    data = load_json(path)
    if data.get("format") != "ocr_label_candidates_v1":
        raise ValueError(f"{path} must be an ocr_label_candidates_v1 file.")
    candidates = [item for item in data.get("candidates", []) if isinstance(item, dict)]
    nonempty = [item for item in candidates if str(item.get("suggested_text", "")).strip()]
    suspicious = [item for item in nonempty if suspicious_text(str(item.get("suggested_text", "")))]
    mode = data.get("preprocess", {}).get("mode") if isinstance(data.get("preprocess"), dict) else "none"
    return {
        "source": path.as_posix(),
        "engine": data.get("engine"),
        "preprocess_mode": mode or "none",
        "entry_count": len(candidates),
        "nonempty_count": len(nonempty),
        "suspicious_count": len(suspicious),
        "numeric_like_count": len(nonempty) - len(suspicious),
        "nonempty_rate": len(nonempty) / len(candidates) if candidates else 0.0,
        "suspicious_rate": len(suspicious) / len(nonempty) if nonempty else 0.0,
        "nonempty_fields": [
            {
                "field": item.get("field"),
                "suggested_text": item.get("suggested_text"),
                "confidence": item.get("confidence"),
            }
            for item in nonempty
        ],
    }


def choose_recommendation(entries: list[dict[str, Any]]) -> dict[str, Any]:
    if not entries:
        return {
            "action": "generate_candidates",
            "reason": "No OCR label candidate files were provided.",
        }
    best = max(entries, key=lambda item: (item["numeric_like_count"], -item["suspicious_count"], item["nonempty_count"]))
    if best["numeric_like_count"] == 0:
        return {
            "action": "manual_label_required",
            "mode": best["preprocess_mode"],
            "reason": "No numeric-like OCR suggestions were produced.",
        }
    if best["suspicious_rate"] > 0.25:
        return {
            "action": "manual_review_required",
            "mode": best["preprocess_mode"],
            "reason": "OCR produced candidates, but suspicious non-numeric text is common for HUD number fields.",
        }
    return {
        "action": "review_candidate_csv",
        "mode": best["preprocess_mode"],
        "reason": "Use the best candidate CSV as review input; do not apply it without manual confirmation.",
    }


def summarize_ocr_label_candidates(paths: list[Path]) -> dict[str, Any]:
    entries = [summarize_file(path) for path in paths]
    return {
        "format": "ocr_label_candidate_summary_v1",
        "valid": True,
        "candidate_file_count": len(entries),
        "entries": entries,
        "recommendation": choose_recommendation(entries),
    }


def main() -> None:
    args = parse_args()
    summary = summarize_ocr_label_candidates(args.candidates)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
