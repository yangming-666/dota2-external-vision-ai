from __future__ import annotations

from .base_adapter import ExternalDetectorAdapter


class YOLOXAdapter(ExternalDetectorAdapter):
    framework_name = "YOLOX"
    install_hint = "Use for lightweight Apache-2.0 real-time detection experiments."
