"""Tests for OCR page number detection module."""

import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path

from paper_chart_qc_worker.ocr import (
    is_tesseract_available,
    detect_page_number_via_ocr,
    verify_ocr_result,
    get_ocr_fallback_status,
)


class TestOCRAvailability:
    """Test OCR availability detection."""

    def test_is_tesseract_available_returns_bool(self):
        """Test that is_tesseract_available returns a boolean."""
        result = is_tesseract_available()
        assert isinstance(result, bool)

    def test_is_tesseract_available_cached(self):
        """Test that availability is cached after first call."""
        # First call should set cache
        result1 = is_tesseract_available()
        # Second call should return cached result
        result2 = is_tesseract_available()
        assert result1 == result2


class TestOCRVerification:
    """Test OCR result verification."""

    def test_verify_ocr_result_with_none(self):
        """Test that None is considered valid (not detected)."""
        assert verify_ocr_result(None) is True

    def test_verify_ocr_result_with_valid_number(self):
        """Test valid page numbers are accepted."""
        assert verify_ocr_result(1) is True
        assert verify_ocr_result(100) is True
        assert verify_ocr_result(9999) is True

    def test_verify_ocr_result_with_invalid_number(self):
        """Test invalid page numbers are rejected."""
        assert verify_ocr_result(0) is False
        assert verify_ocr_result(-1) is False
        assert verify_ocr_result(10000) is False


class TestOCRFallbackStatus:
    """Test OCR fallback status reporting."""

    def test_get_ocr_fallback_status_returns_string(self):
        """Test that status is a string."""
        status = get_ocr_fallback_status()
        assert isinstance(status, str)
        assert status in ("available", "unavailable")


class TestOCRPageDetection:
    """Test OCR page number detection."""

    @patch('paper_chart_qc_worker.ocr.is_tesseract_available')
    def test_detect_returns_none_when_unavailable(self, mock_available):
        """Test that detection returns None when tesseract unavailable."""
        mock_available.return_value = False
        result = detect_page_number_via_ocr("fake_image.tif")
        assert result is None

