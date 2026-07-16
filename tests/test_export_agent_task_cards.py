from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_task_cards import export_task_cards, slug


def test_slug_normalizes_name() -> None:
    assert slug("Capture/HUD") == "capture_hud"
    assert slug("  HUD OCR  ") == "hud_ocr"


def test_export_task_cards_writes_markdown_and_manifest(tmp_path: Path) -> None:
    source = tmp_path / "work_packages.json"
    source.write_text(
        json.dumps(
            {
                "format": "agent_work_packages_v1",
                "safety_boundary": ["no_hooks", "dry_run_by_default"],
                "packages": [
                    {
                        "id": "A1",
                        "name": "Capture/HUD",
                        "status": "in_progress",
                        "scope": "Capture and HUD layout.",
                        "owned_paths": ["vision_ai/screen_capture.py"],
                        "not_responsible_for": ["policy"],
                        "open_source_stack": ["mss"],
                        "deliverables": ["HUD layout schema"],
                        "acceptance_commands": ["python -m pytest tests/test_hud_layout.py"],
                        "safety_boundary": ["screen_capture_only"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    out_dir = tmp_path / "cards"

    manifest = export_task_cards(source, out_dir)

    assert manifest["format"] == "agent_task_cards_v1"
    assert manifest["card_count"] == 1
    card = out_dir / "A1_capture_hud.md"
    assert card.is_file()
    text = card.read_text(encoding="utf-8")
    assert "# A1: Capture/HUD" in text
    assert "`vision_ai/screen_capture.py`" in text
    assert "no_hooks" in text
    assert (out_dir / "manifest.json").is_file()


def test_export_repo_task_cards(tmp_path: Path) -> None:
    manifest = export_task_cards(ROOT / "work_packages.json", tmp_path / "cards")

    assert manifest["card_count"] == 10
    assert (tmp_path / "cards" / "A10_hud_ocr.md").is_file()
