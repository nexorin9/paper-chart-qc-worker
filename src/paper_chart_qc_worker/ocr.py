"""OCR page number detection (optional module).

This module provides OCR-based page number detection using pytesseract.
If tesseract is not available, all functions return None or log a warning.
"""

import re
import logging
from typing import Optional


logger = logging.getLogger(__name__)

# Track whether tesseract is available
_tesseract_available = None


def is_tesseract_available() -> bool:
    """Check if tesseract OCR engine is available.

    Returns:
        True if tesseract is installed and accessible, False otherwise.
    """
    global _tesseract_available
    if _tesseract_available is not None:
        return _tesseract_available

    try:
        import pytesseract
        # Try to run a simple OCR call to verify availability
        pytesseract.get_tesseract_version()
        _tesseract_available = True
        logger.info("tesseract OCR is available")
    except Exception as e:
        _tesseract_available = False
        logger.warning("tesseract OCR is not available: %s", e)

    return _tesseract_available


def detect_page_number_via_ocr(image_path: str) -> Optional[int]:
    """Detect page number from image using OCR.

    This function attempts to read page numbers embedded in scanned images.
    If tesseract is not available, returns None.

    Args:
        image_path: Path to the image file.

    Returns:
        Detected page number (1-indexed) or None if detection fails.
    """
    if not is_tesseract_available():
        return None

    try:
        import pytesseract
        from PIL import Image

        image = Image.open(image_path)
        text = pytesseract.image_to_string(image, config='--psm 6')

        # Look for numeric patterns that look like page numbers
        # Common patterns: "Page 5", "5/10", "第5页", "5"
        patterns = [
            r'Page\s+(\d+)',
            r'P\.?\s*(\d+)',
            r'(\d+)\s*/\s*\d+',
            r'第\s*(\d+)\s*页',
            r'^(\d{1,4})$',
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.MULTILINE)
            if match:
                num = int(match.group(1))
                if 1 <= num <= 9999:
                    return num

        return None

    except Exception as e:
        logger.debug("OCR failed for %s: %s", image_path, e)
        return None


def verify_ocr_result(page_num: Optional[int]) -> bool:
    """Verify that an OCR-detected page number is valid.

    Args:
        page_num: The page number to verify.

    Returns:
        True if valid (None or 1-9999), False otherwise.
    """
    if page_num is None:
        return True  # None is valid (means not detected)
    return 1 <= page_num <= 9999


def get_ocr_fallback_status() -> str:
    """Get human-readable status of OCR availability.

    Returns:
        "available" if tesseract is installed, "unavailable" otherwise.
    """
    return "available" if is_tesseract_available() else "unavailable"