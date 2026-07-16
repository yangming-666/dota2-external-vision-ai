from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CaptureConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    backend: Literal["auto", "mss", "pil", "dxcam"] = "auto"
    source: str = "dota_window"
    window_title: str = "Dota 2"
    wait_interval_seconds: float = Field(default=2.0, gt=0, le=60)
    monitor: int = Field(default=1, ge=1)
    fps: float = Field(default=5.0, gt=0, le=240)
    resize_width: int | None = Field(default=None, gt=0)


class PerceptionConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rois: dict[str, list[int]]
    health_green_threshold: list[int] = Field(default_factory=lambda: [70, 90, 70])
    enemy_red_threshold: list[int] = Field(default_factory=lambda: [120, 45, 45])

    @field_validator("rois")
    @classmethod
    def validate_rois(cls, rois: dict[str, list[int]]) -> dict[str, list[int]]:
        for name, rect in rois.items():
            if len(rect) != 4:
                raise ValueError(f'ROI "{name}" must contain exactly 4 integers')
            if rect[2] <= 0 or rect[3] <= 0:
                raise ValueError(f'ROI "{name}" width and height must be positive')
        return rois

    @field_validator("health_green_threshold", "enemy_red_threshold")
    @classmethod
    def validate_rgb_threshold(cls, threshold: list[int]) -> list[int]:
        if len(threshold) != 3:
            raise ValueError("RGB threshold must contain exactly 3 integers")
        if any(value < 0 or value > 255 for value in threshold):
            raise ValueError("RGB threshold values must be between 0 and 255")
        return threshold


class StrategyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retreat_health_ratio: float = Field(default=0.28, ge=0, le=1)
    hero_status_min_confidence: float = Field(default=0.8, ge=0, le=1)
    attack_candidate_min_confidence: float = Field(default=0.55, ge=0, le=1)


class InputConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    backend: Literal["dry_run", "sendinput", "serial_hid"] = "dry_run"
    serial_port: str = "COM5"
    baudrate: int = Field(default=115200, gt=0)


class SafetyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    wait_for_dota_window: bool = True
    wait_for_game_started: bool = True
    game_started_min_bar_ratio: float = Field(default=0.05, ge=0, le=1)
    game_started_stable_frames: int = Field(default=3, ge=1, le=10_000)
    max_actions_per_second: float = Field(default=2.0, gt=0, le=120)
    require_active_window_title: str = "Dota 2"


class LoggingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    events_path: str = "events/events.jsonl"


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    capture: CaptureConfig
    perception: PerceptionConfig
    strategy: StrategyConfig
    input: InputConfig
    safety: SafetyConfig
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    def to_runtime_dict(self) -> dict:
        return self.model_dump(mode="json")


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as f:
        return AppConfig.model_validate(json.load(f))
