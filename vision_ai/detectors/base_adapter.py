from __future__ import annotations

from typing import Any

from PIL import Image

from ..detection import Detection


class ExternalDetectorAdapter:
    framework_name = "external"
    install_hint = ""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self.config = config or {}

    def detect(self, frame: Image.Image) -> tuple[Detection, ...]:
        raise NotImplementedError(
            f"{self.framework_name} adapter is a boundary stub. "
            f"Install and wire the upstream framework before using it. {self.install_hint}".strip()
        )
