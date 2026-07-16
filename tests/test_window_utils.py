from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.window_utils import MonitorInfo, WindowInfo, rect_intersection_area, select_monitor_for_window


def test_rect_intersection_area_handles_disjoint_and_overlapping_rects() -> None:
    assert rect_intersection_area(0, 0, 100, 100, 200, 200, 50, 50) == 0
    assert rect_intersection_area(0, 0, 100, 100, 50, 25, 100, 100) == 50 * 75


def test_select_monitor_for_window_prefers_largest_overlap() -> None:
    monitors = [
        MonitorInfo(index=1, left=0, top=0, width=1920, height=1080, primary=True),
        MonitorInfo(index=2, left=-1920, top=0, width=1920, height=1080, primary=False),
    ]
    window = WindowInfo(hwnd=1, title="Dota 2", left=-1800, top=80, width=1600, height=900)

    selected = select_monitor_for_window(window, monitors)

    assert selected is not None
    assert selected.index == 2


def test_select_monitor_for_window_returns_none_when_window_is_off_all_monitors() -> None:
    selected = select_monitor_for_window(
        WindowInfo(hwnd=1, title="Dota 2", left=5000, top=5000, width=800, height=600),
        [MonitorInfo(index=1, left=0, top=0, width=1920, height=1080, primary=True)],
    )

    assert selected is None
