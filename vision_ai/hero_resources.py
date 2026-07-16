from __future__ import annotations

from .hud_resource_ocr import ResourceValueCandidate, best_resource_value
from .types import HeroStatus


def _clamp_ratio(value: float | None) -> float | None:
    if value is None:
        return None
    return max(0.0, min(float(value), 1.0))


def _candidate_confidence(candidates: tuple[ResourceValueCandidate | None, ...]) -> float | None:
    parsed = [candidate.confidence for candidate in candidates if candidate is not None]
    if not parsed:
        return None
    return min(parsed) if len(parsed) > 1 else parsed[0]


def hero_status_from_resource_text(
    *,
    health_text: str | None = None,
    mana_text: str | None = None,
    fallback_health_ratio: float | None = None,
    fallback_mana_ratio: float | None = None,
    fallback_confidence: float = 0.0,
    level: int | None = None,
) -> HeroStatus:
    health = best_resource_value(health_text) if health_text else None
    mana = best_resource_value(mana_text) if mana_text else None

    health_ratio = health.ratio if health is not None else _clamp_ratio(fallback_health_ratio)
    mana_ratio = mana.ratio if mana is not None else _clamp_ratio(fallback_mana_ratio)
    parsed_confidence = _candidate_confidence((health, mana))
    confidence = parsed_confidence if parsed_confidence is not None else fallback_confidence

    return HeroStatus(
        health_ratio=health_ratio,
        mana_ratio=mana_ratio,
        health_current=health.current if health is not None else None,
        health_max=health.maximum if health is not None else None,
        mana_current=mana.current if mana is not None else None,
        mana_max=mana.maximum if mana is not None else None,
        level=level,
        is_alive=None if health_ratio is None else health_ratio > 0.01,
        confidence=max(0.0, min(confidence, 1.0)),
    )
