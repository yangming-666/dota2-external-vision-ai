from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai import screen_capture as capture_module  # noqa: E402
from vision_ai.screen_capture import ScreenCapture  # noqa: E402
from vision_ai.window_utils import WindowInfo  # noqa: E402


class FakeCamera:
    def __init__(self) -> None:
        self.regions: list[tuple[int, int, int, int] | None] = []

    def grab(self, region=None):
        self.regions.append(region)
        return object()


class FakeDxcam:
    def __init__(self) -> None:
        self.created_output_indices: list[int] = []
        self.camera = FakeCamera()

    def create(self, output_idx=0):
        self.created_output_indices.append(output_idx)
        return self.camera


def test_screen_capture_uses_dxcam_region_for_window(monkeypatch) -> None:
    fake_dxcam = FakeDxcam()
    monkeypatch.setattr(capture_module, "dxcam", fake_dxcam)
    monkeypatch.setattr(capture_module.Image, "fromarray", lambda frame: Image.new("RGB", (4, 3)))
    monkeypatch.setattr(
        capture_module,
        "find_window_by_title",
        lambda title: WindowInfo(1, title, 10, 20, 40, 30),
    )

    capture = ScreenCapture({"backend": "dxcam", "source": "dota_window", "window_title": "Dota 2", "monitor": 2})
    image = capture.grab(wait=False)

    assert fake_dxcam.created_output_indices == [1]
    assert fake_dxcam.camera.regions == [(10, 20, 50, 50)]
    assert image.size == (4, 3)
    assert capture.last_window == WindowInfo(1, "Dota 2", 10, 20, 40, 30)


def test_screen_capture_uses_dxcam_full_output_without_window_source(monkeypatch) -> None:
    fake_dxcam = FakeDxcam()
    monkeypatch.setattr(capture_module, "dxcam", fake_dxcam)
    monkeypatch.setattr(capture_module.Image, "fromarray", lambda frame: Image.new("RGB", (4, 3)))

    capture = ScreenCapture({"backend": "dxcam", "source": "monitor", "monitor": 1})
    image = capture.grab(wait=False)

    assert fake_dxcam.camera.regions == [None]
    assert image.size == (4, 3)


def test_screen_capture_requires_dxcam_when_backend_is_explicit(monkeypatch) -> None:
    monkeypatch.setattr(capture_module, "dxcam", None)

    with pytest.raises(ImportError, match="dxcam"):
        ScreenCapture({"backend": "dxcam"})


def test_screen_capture_rejects_unknown_backend() -> None:
    with pytest.raises(ValueError, match="Unsupported capture backend"):
        ScreenCapture({"backend": "unknown"})
