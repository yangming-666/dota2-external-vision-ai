from __future__ import annotations

from dataclasses import dataclass

from .types import HudLayout, Rect


@dataclass(frozen=True)
class OCRROI:
    field: str
    rect: Rect
    source: str
    confidence: float


def clamp_rect(rect: Rect, width: int | None = None, height: int | None = None) -> Rect:
    x = max(0, rect.x)
    y = max(0, rect.y)
    w = max(1, rect.width)
    h = max(1, rect.height)
    if width is not None:
        x = min(x, max(0, width - 1))
        w = max(1, min(w, max(1, width - x)))
    if height is not None:
        y = min(y, max(0, height - 1))
        h = max(1, min(h, max(1, height - y)))
    return Rect(x, y, w, h)


def relative_rect(anchor: Rect, x: float, y: float, width: float, height: float) -> Rect:
    return Rect(
        x=round(anchor.x + anchor.width * x),
        y=round(anchor.y + anchor.height * y),
        width=max(1, round(anchor.width * width)),
        height=max(1, round(anchor.height * height)),
    )


def derive_bar_number_rois(hud: HudLayout) -> tuple[OCRROI, ...]:
    confidence = hud.confidence * 0.85
    return (
        OCRROI(
            "health_value",
            relative_rect(hud.health_bar, 0.25, -0.22, 1.3, 1.55),
            "health_bar",
            confidence,
        ),
        OCRROI(
            "mana_value",
            relative_rect(hud.mana_bar, 0.25, -0.28, 1.3, 1.7),
            "mana_bar",
            confidence,
        ),
    )


def derive_ability_cooldown_rois(hud: HudLayout, slots: int = 6) -> tuple[OCRROI, ...]:
    # Dota HUD ability icons sit above and slightly left of the health/mana bars.
    bar = hud.health_bar
    slot_size = max(1, round(bar.height * 3.4))
    gap = max(1, round(slot_size * 0.16))
    total_width = slots * slot_size + (slots - 1) * gap
    start_x = bar.x + round(bar.width * 0.18)
    y = max(0, bar.y - round(slot_size * 1.35))
    confidence = hud.confidence * 0.45

    rois: list[OCRROI] = []
    for index in range(slots):
        x = start_x + index * (slot_size + gap)
        # If the estimated strip overruns the health bar too much, slide it back.
        if x + slot_size > bar.x + max(bar.width, total_width):
            x = bar.x + max(0, bar.width - (slots - index) * (slot_size + gap))
        rois.append(
            OCRROI(
                f"ability_{index + 1}_cooldown",
                Rect(x, y, slot_size, slot_size),
                "health_bar_relative",
                confidence,
            )
        )
    return tuple(rois)


def derive_item_quantity_rois(hud: HudLayout, slots: int = 6) -> tuple[OCRROI, ...]:
    # Item slots are generally to the right of the bar region. This is a coarse OCR sampling prior.
    bar = hud.health_bar
    slot_size = max(1, round(bar.height * 3.2))
    gap = max(1, round(slot_size * 0.18))
    start_x = bar.x + bar.width + round(slot_size * 0.3)
    start_y = max(0, bar.y - round(slot_size * 1.2))
    confidence = hud.confidence * 0.35

    rois: list[OCRROI] = []
    for index in range(slots):
        col = index % 3
        row = index // 3
        x = start_x + col * (slot_size + gap)
        y = start_y + row * (slot_size + gap)
        rois.append(
            OCRROI(
                f"item_{index + 1}_quantity",
                Rect(x, y, slot_size, slot_size),
                "health_bar_relative",
                confidence,
            )
        )
    return tuple(rois)


def derive_level_roi(hud: HudLayout) -> OCRROI:
    bar = hud.health_bar
    size = max(1, round(bar.height * 2.0))
    return OCRROI(
        "hero_level",
        Rect(max(0, bar.x - round(size * 2.4)), max(0, bar.y - round(size * 0.5)), size, size),
        "health_bar_relative",
        hud.confidence * 0.35,
    )


def derive_money_roi(hud: HudLayout) -> OCRROI:
    bar = hud.health_bar
    return OCRROI(
        "gold",
        Rect(
            bar.x + bar.width + round(bar.height * 11.0),
            bar.y + round(bar.height * 0.1),
            round(bar.height * 5.0),
            round(bar.height * 1.4),
        ),
        "health_bar_relative",
        hud.confidence * 0.25,
    )


def derive_hud_ocr_rois(hud: HudLayout) -> tuple[OCRROI, ...]:
    if hud.confidence <= 0:
        return ()
    rois = [
        derive_level_roi(hud),
        *derive_bar_number_rois(hud),
        *derive_ability_cooldown_rois(hud),
        *derive_item_quantity_rois(hud),
        derive_money_roi(hud),
    ]
    return tuple(rois)
