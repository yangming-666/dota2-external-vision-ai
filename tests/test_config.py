from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.config import AppConfig, load_config


def test_loads_example_config() -> None:
    config = load_config(ROOT / "config.example.json")

    assert isinstance(config, AppConfig)
    runtime = config.to_runtime_dict()
    assert runtime["input"]["backend"] == "dry_run"
    assert runtime["strategy"]["hero_status_min_confidence"] == 0.8
    assert runtime["perception"]["rois"]["health_bar"] == [432, 930, 328, 18]
    assert runtime["logging"]["enabled"] is False
    assert runtime["logging"]["events_path"] == "events/events.jsonl"


def test_invalid_backend_fails() -> None:
    raw = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
    raw["input"]["backend"] = "unknown"

    with pytest.raises(ValidationError):
        AppConfig.model_validate(raw)


def test_invalid_roi_fails() -> None:
    raw = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
    raw["perception"]["rois"]["health_bar"] = [432, 930, 0, 18]

    with pytest.raises(ValidationError):
        AppConfig.model_validate(raw)
