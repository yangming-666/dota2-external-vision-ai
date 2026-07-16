from __future__ import annotations

from .base_adapter import ExternalDetectorAdapter


class MMDetectionAdapter(ExternalDetectorAdapter):
    framework_name = "MMDetection"
    install_hint = "Preferred for long-term Apache-2.0 training/evaluation baselines."
