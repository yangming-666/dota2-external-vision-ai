from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageGrab

from .window_utils import WindowInfo, find_window_by_title

try:
    import mss
except ImportError:  # pragma: no cover - optional dependency
    mss = None

try:
    import dxcam
except ImportError:  # pragma: no cover - optional dependency
    dxcam = None


@dataclass
class ScreenCapture:
    config: dict[str, Any]

    def __post_init__(self) -> None:
        self.backend = str(self.config.get("backend", "auto")).lower()
        if self.backend not in {"auto", "mss", "pil", "dxcam"}:
            raise ValueError(f"Unsupported capture backend: {self.backend}")
        self._sct = mss.mss() if self.backend in {"auto", "mss"} and mss else None
        if self.backend == "mss" and self._sct is None:
            raise ImportError("mss capture backend is not installed.")
        self._dxcam = self._create_dxcam() if self.backend == "dxcam" else None
        self.last_window: WindowInfo | None = None

    def grab(self, wait: bool = True, wait_timeout: float | None = None) -> Image.Image:
        rect = self._capture_rect(wait, wait_timeout)
        if self._dxcam is not None:
            img = self._grab_dxcam(rect)
        elif self._sct is not None and rect is not None:
            raw = self._sct.grab({"left": rect[0], "top": rect[1], "width": rect[2], "height": rect[3]})
            img = Image.frombytes("RGB", raw.size, raw.rgb)
        elif self._sct is not None:
            monitor_index = int(self.config.get("monitor", 1))
            monitor = self._sct.monitors[monitor_index]
            raw = self._sct.grab(monitor)
            img = Image.frombytes("RGB", raw.size, raw.rgb)
        elif rect is not None:
            x, y, w, h = rect
            img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
        else:
            img = ImageGrab.grab()

        resize_width = self.config.get("resize_width")
        if resize_width and img.width != int(resize_width):
            ratio = int(resize_width) / img.width
            img = img.resize((int(resize_width), int(img.height * ratio)))
        return img

    def _create_dxcam(self) -> Any:
        if dxcam is None:
            raise ImportError("dxcam capture backend is not installed.")
        monitor_index = int(self.config.get("monitor", 1)) - 1
        return dxcam.create(output_idx=max(monitor_index, 0))

    def _grab_dxcam(self, rect: tuple[int, int, int, int] | None) -> Image.Image:
        region = None
        if rect is not None:
            x, y, width, height = rect
            region = (x, y, x + width, y + height)
        frame = self._dxcam.grab(region=region)
        if frame is None:
            raise RuntimeError("dxcam returned no frame.")
        return Image.fromarray(frame).convert("RGB")

    def _capture_rect(self, wait: bool, wait_timeout: float | None) -> tuple[int, int, int, int] | None:
        source = str(self.config.get("source", "dota_window")).lower()
        if source not in {"dota_window", "window"}:
            return None

        title = str(self.config.get("window_title", "Dota 2"))
        started = time.monotonic()
        while True:
            window = find_window_by_title(title)
            if window is not None:
                self.last_window = window
                return (window.left, window.top, window.width, window.height)
            if not wait:
                return None
            if wait_timeout is not None and time.monotonic() - started >= wait_timeout:
                raise TimeoutError(f'Window containing "{title}" was not found.')
            print(f'waiting for window "{title}"...')
            time.sleep(float(self.config.get("wait_interval_seconds", 2.0)))
