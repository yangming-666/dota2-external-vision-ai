from __future__ import annotations

from .base_adapter import ExternalDetectorAdapter


class RFDETRAdapter(ExternalDetectorAdapter):
    framework_name = "RF-DETR"
    install_hint = "Use for modern detector experiments after dataset manifests are stable."
