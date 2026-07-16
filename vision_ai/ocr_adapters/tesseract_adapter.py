from __future__ import annotations

from .base_adapter import ExternalOCRAdapter


class TesseractAdapter(ExternalOCRAdapter):
    framework_name = "Tesseract"
    install_hint = "Backup option for high-contrast fixed numeric ROIs only."
