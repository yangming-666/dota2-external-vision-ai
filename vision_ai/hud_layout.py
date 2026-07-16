from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

BASE_WIDTH = 1920
BASE_HEIGHT = 1080

BASE_ROIS = {
    "health_bar": [432, 930, 328, 18],
    "mana_bar": [432, 950, 328, 14],
    "center_play_area": [320, 160, 1280, 720],
    "minimap": [10, 760, 280, 280],
}

ROI_COLORS = {
    "health_bar": "lime",
    "mana_bar": "cyan",
    "center_play_area": "yellow",
    "minimap": "magenta",
}


def scale_rect(rect: list[int], width: int, height: int) -> list[int]:
    sx = width / BASE_WIDTH
    sy = height / BASE_HEIGHT
    x, y, w, h = rect
    return [round(x * sx), round(y * sy), max(1, round(w * sx)), max(1, round(h * sy))]


def default_hud_rois(width: int, height: int) -> dict[str, list[int]]:
    return {name: scale_rect(rect, width, height) for name, rect in BASE_ROIS.items()}


def is_health_pixel(r: int, g: int, b: int) -> bool:
    return g >= 95 and g > r * 1.15 and g > b * 1.15


def is_mana_pixel(r: int, g: int, b: int) -> bool:
    return b >= 110 and b > r * 1.2 and b >= g * 0.9


def group_runs(values: list[int], max_gap: int = 1) -> list[tuple[int, int]]:
    if not values:
        return []
    runs: list[tuple[int, int]] = []
    start = values[0]
    prev = values[0]
    for value in values[1:]:
        if value <= prev + max(1, max_gap):
            prev = value
            continue
        runs.append((start, prev))
        start = value
        prev = value
    runs.append((start, prev))
    return runs


def detect_color_bar(image: Image.Image, color: str) -> list[int] | None:
    rgb = image.convert("RGB")
    width, height = rgb.size
    y_start = int(height * 0.45)
    y_end = int(height * 0.98)
    stride = max(1, width // 960)
    min_row_hits = max(45, int(width * 0.08 / stride))
    predicate = is_health_pixel if color == "health" else is_mana_pixel

    candidate_rows: list[int] = []
    for y in range(y_start, y_end):
        hits = 0
        for x in range(0, width, stride):
            if predicate(*rgb.getpixel((x, y))):
                hits += 1
        if hits >= min_row_hits:
            candidate_rows.append(y)

    row_runs = [(a, b) for a, b in group_runs(candidate_rows) if b - a + 1 >= 8]
    if not row_runs:
        return None

    best_rect: list[int] | None = None
    best_score = 0
    for top, bottom in row_runs:
        sample_y = (top + bottom) // 2
        xs = [x for x in range(0, width, stride) if predicate(*rgb.getpixel((x, sample_y)))]
        x_runs = group_runs(xs, max_gap=stride)
        if not x_runs:
            continue
        left, right = max(x_runs, key=lambda r: r[1] - r[0])
        left = max(0, left - 4 * stride)
        right = min(width - 1, right + 4 * stride)
        bar_width = right - left + 1
        bar_height = bottom - top + 1
        score = bar_width * bar_height
        if bar_width >= width * 0.09 and score > best_score:
            best_rect = [left, top, bar_width, bar_height]
            best_score = score
    return best_rect


def detect_hud_rois(image: Image.Image) -> dict[str, list[int]]:
    width, height = image.size
    rois = default_hud_rois(width, height)
    health = detect_color_bar(image, "health")
    mana = detect_color_bar(image, "mana")
    if health is not None and mana is not None:
        hx, hy, hw, hh = health
        mx, my, mw, mh = mana
        left = min(hx, mx)
        right = max(hx + hw, mx + mw)
        rois["health_bar"] = [left, max(0, hy - 2), right - left, hh + 4]
        rois["mana_bar"] = [left, max(0, my - 2), right - left, mh + 4]

        center_top = max(0, int(height * 0.08))
        center_bottom = max(center_top + 1, min(height, rois["health_bar"][1] - 12))
        rois["center_play_area"] = [0, center_top, width, center_bottom - center_top]

        minimap_size = min(int(width * 0.16), int(height * 0.28))
        rois["minimap"] = [0, height - minimap_size, minimap_size, minimap_size]
    return rois


def draw_preview(image: Image.Image, rois: dict[str, list[int]], out_path: Path) -> None:
    preview = image.copy()
    draw = ImageDraw.Draw(preview)
    for name, rect in rois.items():
        x, y, w, h = rect
        color = ROI_COLORS.get(name, "red")
        draw.rectangle((x, y, x + w, y + h), outline=color, width=3)
        draw.text((x + 4, y + 4), name, fill=color)
    preview.save(out_path)
