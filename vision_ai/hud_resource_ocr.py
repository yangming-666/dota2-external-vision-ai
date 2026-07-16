from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ResourceValueCandidate:
    current: int
    maximum: int
    ratio: float
    source_text: str
    normalized_text: str
    confidence: float
    correction: str = "none"


def normalize_resource_text(value: str) -> str:
    return value.replace("／", "/").replace("⁄", "/").replace("\\", "/").replace("|", "/")


def digit_string(value: str) -> str:
    return "".join(char for char in normalize_resource_text(value) if char.isdigit())


def resource_candidate(current: int, maximum: int, source_text: str, normalized: str, confidence: float, correction: str) -> ResourceValueCandidate | None:
    if current < 0 or maximum <= 0:
        return None
    if current > maximum * 2:
        return None
    return ResourceValueCandidate(
        current=current,
        maximum=maximum,
        ratio=max(0.0, min(current / maximum, 1.0)),
        source_text=source_text,
        normalized_text=normalized,
        confidence=max(0.0, min(confidence, 1.0)),
        correction=correction,
    )


def explicit_resource_candidate(text: str) -> ResourceValueCandidate | None:
    normalized = normalize_resource_text(text)
    groups = re.findall(r"\d+", normalized)
    if len(groups) < 2:
        return None
    return resource_candidate(int(groups[0]), int(groups[1]), text, normalized, 1.0, "explicit_separator")


def split_digit_candidates(text: str, digits: str, correction: str, confidence: float) -> list[ResourceValueCandidate]:
    candidates: list[ResourceValueCandidate] = []
    for split in range(1, len(digits)):
        current = int(digits[:split])
        maximum = int(digits[split:])
        candidate = resource_candidate(current, maximum, text, f"{digits[:split]}/{digits[split:]}", confidence, correction)
        if candidate is not None:
            candidates.append(candidate)
    return candidates


def candidate_resource_values(text: str, *, allow_single_deletion: bool = True) -> tuple[ResourceValueCandidate, ...]:
    explicit = explicit_resource_candidate(text)
    if explicit is not None:
        return (explicit,)

    digits = digit_string(text)
    candidates = split_digit_candidates(text, digits, "split_digits", 0.72) if len(digits) >= 2 else []
    if allow_single_deletion and len(digits) >= 3:
        seen = {candidate.normalized_text for candidate in candidates}
        for index in range(len(digits)):
            shortened = digits[:index] + digits[index + 1 :]
            if len(shortened) < 2:
                continue
            for candidate in split_digit_candidates(text, shortened, f"delete_digit_{index}", 0.58):
                if candidate.normalized_text not in seen:
                    candidates.append(candidate)
                    seen.add(candidate.normalized_text)
    return tuple(
        sorted(
            candidates,
            key=lambda item: (
                item.confidence,
                item.current <= item.maximum,
                item.maximum,
                -abs(item.ratio - 0.5),
            ),
            reverse=True,
        )
    )


def best_resource_value(text: str) -> ResourceValueCandidate | None:
    candidates = candidate_resource_values(text)
    if not candidates:
        return None
    return max(candidates, key=_resource_candidate_rank)


def _resource_candidate_rank(candidate: ResourceValueCandidate) -> tuple[int, int, float, float, int]:
    current_digits = len(str(candidate.current))
    maximum_digits = len(str(candidate.maximum))
    digit_balance = -abs(current_digits - maximum_digits)
    boundary_score = _correction_boundary_score(candidate.correction, current_digits)
    ratio_plausibility = -abs(candidate.ratio - 0.5)
    maximum_penalty = -abs(candidate.maximum - 700)
    return (
        digit_balance,
        boundary_score,
        ratio_plausibility,
        candidate.confidence,
        maximum_penalty,
        candidate.current,
    )


def _correction_boundary_score(correction: str, current_digits: int) -> int:
    match = re.fullmatch(r"delete_digit_(\d+)", correction)
    if match is None:
        return 0
    deleted_index = int(match.group(1))
    return -abs(deleted_index - current_digits)
