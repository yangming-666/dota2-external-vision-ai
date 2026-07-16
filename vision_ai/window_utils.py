from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    title: str
    left: int
    top: int
    width: int
    height: int


@dataclass(frozen=True)
class WindowSnapshot:
    hwnd: int
    title: str
    left: int
    top: int
    width: int
    height: int
    visible: bool
    minimized: bool
    title_matches: bool
    process_id: int | None = None


@dataclass(frozen=True)
class MonitorInfo:
    index: int
    left: int
    top: int
    width: int
    height: int
    primary: bool = False


def rect_intersection_area(
    a_left: int,
    a_top: int,
    a_width: int,
    a_height: int,
    b_left: int,
    b_top: int,
    b_width: int,
    b_height: int,
) -> int:
    left = max(a_left, b_left)
    top = max(a_top, b_top)
    right = min(a_left + a_width, b_left + b_width)
    bottom = min(a_top + a_height, b_top + b_height)
    return max(0, right - left) * max(0, bottom - top)


def select_monitor_for_window(window: WindowInfo, monitors: list[MonitorInfo]) -> MonitorInfo | None:
    if not monitors:
        return None
    ranked = sorted(
        monitors,
        key=lambda monitor: (
            rect_intersection_area(
                window.left,
                window.top,
                window.width,
                window.height,
                monitor.left,
                monitor.top,
                monitor.width,
                monitor.height,
            ),
            monitor.primary,
            -monitor.index,
        ),
        reverse=True,
    )
    best = ranked[0]
    area = rect_intersection_area(
        window.left,
        window.top,
        window.width,
        window.height,
        best.left,
        best.top,
        best.width,
        best.height,
    )
    return best if area > 0 else None


def list_display_monitors() -> list[MonitorInfo]:
    if not hasattr(ctypes, "windll"):
        return []

    user32 = ctypes.windll.user32
    monitors: list[MonitorInfo] = []

    class MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    enum_monitor_proc = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HMONITOR,
        wintypes.HDC,
        ctypes.POINTER(wintypes.RECT),
        wintypes.LPARAM,
    )

    def callback(hmonitor: int, _hdc: int, _rect: object, _lparam: int) -> bool:
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if not user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            return True
        rect = info.rcMonitor
        monitors.append(
            MonitorInfo(
                index=len(monitors) + 1,
                left=int(rect.left),
                top=int(rect.top),
                width=int(rect.right - rect.left),
                height=int(rect.bottom - rect.top),
                primary=bool(info.dwFlags & 1),
            )
        )
        return True

    user32.EnumDisplayMonitors(0, 0, enum_monitor_proc(callback), 0)
    return monitors


def list_top_level_windows(
    title_part: str = "",
    min_width: int = 1,
    min_height: int = 1,
    include_untitled: bool = False,
) -> list[WindowSnapshot]:
    title_part = title_part.lower().strip()
    if not hasattr(ctypes, "windll"):
        return []

    user32 = ctypes.windll.user32
    windows: list[WindowSnapshot] = []
    enum_windows_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd: int, _lparam: int) -> bool:
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0 and not include_untitled:
            return True

        buffer = ctypes.create_unicode_buffer(length + 1)
        if length > 0:
            user32.GetWindowTextW(hwnd, buffer, length + 1)
        title = buffer.value

        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return True
        width = int(rect.right - rect.left)
        height = int(rect.bottom - rect.top)
        if width < min_width or height < min_height:
            return True

        process_id = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
        windows.append(
            WindowSnapshot(
                hwnd=int(hwnd),
                title=title,
                left=int(rect.left),
                top=int(rect.top),
                width=width,
                height=height,
                visible=bool(user32.IsWindowVisible(hwnd)),
                minimized=bool(user32.IsIconic(hwnd)),
                title_matches=bool(title_part and title_part in title.lower()),
                process_id=int(process_id.value) if process_id.value else None,
            )
        )
        return True

    user32.EnumWindows(enum_windows_proc(callback), 0)
    return windows


def find_window_by_title(title_part: str) -> WindowInfo | None:
    title_part = title_part.lower().strip()
    if not title_part:
        return None
    if not hasattr(ctypes, "windll"):
        return None

    user32 = ctypes.windll.user32
    result: WindowInfo | None = None

    enum_windows_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd: int, _lparam: int) -> bool:
        nonlocal result
        if result is not None:
            return False
        if not user32.IsWindowVisible(hwnd):
            return True
        if user32.IsIconic(hwnd):
            return True

        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True

        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        title = buffer.value
        if title_part not in title.lower():
            return True

        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return True

        width = int(rect.right - rect.left)
        height = int(rect.bottom - rect.top)
        if width < 300 or height < 200:
            return True

        result = WindowInfo(int(hwnd), title, int(rect.left), int(rect.top), width, height)
        return False

    user32.EnumWindows(enum_windows_proc(callback), 0)
    return result
