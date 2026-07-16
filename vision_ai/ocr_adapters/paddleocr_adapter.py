from __future__ import annotations

from .base_adapter import ExternalOCRAdapter


class PaddleOCRAdapter(ExternalOCRAdapter):
    framework_name = "PaddleOCR"
    install_hint = "Preferred for Chinese/English HUD text and robust OCR experiments."
