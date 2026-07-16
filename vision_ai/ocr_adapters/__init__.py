from .adapters import create_ocr_reader
from .paddleocr_adapter import PaddleOCRAdapter
from .rapidocr_adapter import RapidOCRAdapter
from .tesseract_adapter import TesseractAdapter

__all__ = [
    "PaddleOCRAdapter",
    "RapidOCRAdapter",
    "TesseractAdapter",
    "create_ocr_reader",
]
