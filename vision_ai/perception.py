from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from PIL import Image

from .hero_resources import hero_status_from_resource_text
from .types import GameState, HeroStatus, HudLayout, UnitCandidate
from .types import Rect as StateRect

Rect = tuple[int, int, int, int]


def _roi(config: dict[str, Any], name: str, image: Image.Image) -> Rect:
    raw = config.get("rois", {}).get(name)
    if raw is None:
        return (0, 0, image.width, image.height)
    x, y, w, h = [int(v) for v in raw]
    return (x, y, max(1, w), max(1, h))


def _crop(image: Image.Image, rect: Rect) -> Image.Image:
    x, y, w, h = rect
    return image.crop((x, y, x + w, y + h))


def _channel_ratio(image: Image.Image, minimum: tuple[int, int, int], dominant: int) -> float:
    rgb = image.convert("RGB")
    matched_columns = 0
    for x in range(rgb.width):
        column_hits = 0
        for y in range(rgb.height):
            r, g, b = rgb.getpixel((x, y))
            values = (r, g, b)
            if r >= minimum[0] and g >= minimum[1] and b >= minimum[2] and values[dominant] == max(values):
                column_hits += 1
        if column_hits >= max(1, int(rgb.height * 0.15)):
            matched_columns += 1
    return matched_columns / rgb.width if rgb.width else 0.0


@dataclass
class Perception:
    config: dict[str, Any]

    def estimate(self, frame: Image.Image) -> GameState:
        notes: list[str] = []
        hud = self._estimate_hud_layout(frame)
        health_ratio = self._estimate_bar_ratio(frame, "health_bar", "health_green_threshold", 1)
        mana_ratio = self._estimate_bar_ratio(frame, "mana_bar", "health_green_threshold", 2)
        enemies = self._estimate_enemy_candidates(frame)
        hero_confidence = self._hero_confidence(health_ratio, mana_ratio)
        hero = self.build_hero_status(
            fallback_health_ratio=health_ratio,
            fallback_mana_ratio=mana_ratio,
            fallback_confidence=hero_confidence,
        )

        if health_ratio is None:
            notes.append("health_unavailable")
        elif health_ratio < 0.05:
            notes.append("health_low_or_hud_uncertain")
        if mana_ratio is None:
            notes.append("mana_unavailable")
        elif mana_ratio < 0.05:
            notes.append("mana_low_or_hud_uncertain")
        if not enemies:
            notes.append("no_visible_enemy_candidate")

        return GameState(
            timestamp=time.time(),
            health_ratio=health_ratio,
            mana_ratio=mana_ratio,
            hero=hero,
            hud=hud,
            visible_enemies=tuple(enemies),
            notes=tuple(notes),
        )

    def is_game_started(self, state: GameState, min_bar_ratio: float = 0.03) -> bool:
        if state.health_ratio is None or state.mana_ratio is None:
            return False
        return state.health_ratio >= min_bar_ratio and state.mana_ratio >= min_bar_ratio

    def build_hero_status(
        self,
        *,
        health_text: str | None = None,
        mana_text: str | None = None,
        fallback_health_ratio: float | None = None,
        fallback_mana_ratio: float | None = None,
        fallback_confidence: float = 0.0,
    ) -> HeroStatus:
        return hero_status_from_resource_text(
            health_text=health_text,
            mana_text=mana_text,
            fallback_health_ratio=fallback_health_ratio,
            fallback_mana_ratio=fallback_mana_ratio,
            fallback_confidence=fallback_confidence,
        )

    def _estimate_hud_layout(self, frame: Image.Image) -> HudLayout:
        rois = self.config.get("rois", {})
        health = self._state_rect(rois.get("health_bar"), frame)
        mana = self._state_rect(rois.get("mana_bar"), frame)
        play = self._state_rect(rois.get("center_play_area"), frame)
        minimap = self._state_rect(rois.get("minimap"), frame)
        confidence = 1.0 if all(r.width > 1 and r.height > 1 for r in (health, mana, play, minimap)) else 0.0
        return HudLayout(health, mana, play, minimap, confidence)

    def _state_rect(self, raw: Any, frame: Image.Image) -> StateRect:
        if raw is None:
            return StateRect(0, 0, frame.width, frame.height)
        x, y, w, h = [int(v) for v in raw]
        return StateRect(x, y, max(1, w), max(1, h))

    def _hero_confidence(self, health_ratio: float | None, mana_ratio: float | None) -> float:
        if health_ratio is None or mana_ratio is None:
            return 0.0
        confidence = 0.25
        if health_ratio >= 0.05:
            confidence += 0.35
        if mana_ratio >= 0.05:
            confidence += 0.35
        return min(confidence, 1.0)

    def _estimate_bar_ratio(
        self, frame: Image.Image, roi_name: str, threshold_name: str, dominant: int
    ) -> float | None:
        rect = _roi(self.config, roi_name, frame)
        if rect[2] <= 1 or rect[3] <= 1:
            return None
        threshold = tuple(self.config.get(threshold_name, [70, 90, 70]))
        return _channel_ratio(_crop(frame, rect), threshold, dominant)

    def _estimate_enemy_candidates(self, frame: Image.Image) -> list[UnitCandidate]:
        rect = _roi(self.config, "center_play_area", frame)
        crop = _crop(frame, rect).convert("RGB")
        threshold = tuple(self.config.get("enemy_red_threshold", [120, 45, 45]))

        xs: list[int] = []
        ys: list[int] = []
        stride = 8
        for y in range(0, crop.height, stride):
            for x in range(0, crop.width, stride):
                r, g, b = crop.getpixel((x, y))
                if r >= threshold[0] and g <= threshold[1] and b <= threshold[2]:
                    xs.append(x)
                    ys.append(y)

        if not xs:
            return []

        density = min(len(xs) * stride * stride / (crop.width * crop.height), 1.0)
        if density < 0.0005:
            return []

        cx = rect[0] + int(sum(xs) / len(xs))
        cy = rect[1] + int(sum(ys) / len(ys))
        confidence = min(0.35 + density * 120, 0.95)
        return [UnitCandidate(cx, cy, confidence, "red_screen_candidate")]
