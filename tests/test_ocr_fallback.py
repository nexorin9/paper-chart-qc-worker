"""Tests for OCR fallback behavior when tesseract is unavailable."""

import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path

from paper_chart_qc_worker.ocr import (
    is_tesseract_available,
    detect_page_number_via_ocr,
    verify_ocr_result,
    get_ocr_fallback_status,
)


class TestOCRFallbackBehavior:
    """Test that OCR gracefully falls back when tesseract is unavailable."""

    @patch('paper_chart_qc_worker.ocr.is_tesseract_available')
    def test_detect_returns_none_when_tesseract_unavailable(self, mock_available):
        """Test that detect_page_number_via_ocr returns None when OCR unavailable."""
        mock_available.return_value = False
        result = detect_page_number_via_ocr("fake_image.tif")
        assert result is None

    @patch('paper_chart_qc_worker.ocr.is_tesseract_available')
    def test_detect_returns_none_for_any_image_when_unavailable(self, mock_available):
        """Test fallback works for various image paths."""
        mock_available.return_value = False
        test_paths = [
            "chart001_page01.tif",
            "C:/scans/patient_001/001.png",
            "/var/data/image.jpg",
        ]
        for path in test_paths:
            result = detect_page_number_via_ocr(path)
            assert result is None, f"Expected None for {path}, got {result}"

    def test_verify_ocr_result_accepts_none(self):
        """Test that None (not detected) is a valid OCR result."""
        # None means "could not detect" which is valid for fallback
        assert verify_ocr_result(None) is True

    @patch('paper_chart_qc_worker.ocr.is_tesseract_available')
    def test_fallback_status_is_unavailable_when_tesseract_missing(self, mock_available):
        """Test status correctly reports unavailability."""
        mock_available.return_value = False
        status = get_ocr_fallback_status()
        assert status == "unavailable"


class TestOCRUnavailabileDoesNotRaise:
    """Test that OCR module doesn't raise exceptions when tesseract missing."""

    @patch('paper_chart_qc_worker.ocr.is_tesseract_available')
    def test_detect_page_number_via_ocr_does_not_raise(self, mock_available):
        """Test detect doesn't raise when tesseract unavailable."""
        mock_available.return_value = False
        # Should not raise any exception
        result = detect_page_number_via_ocr("any_path.tif")
        assert result is None

    @patch('paper_chart_qc_worker.ocr.is_tesseract_available')
    def test_verify_ocr_result_does_not_raise_on_invalid(self, mock_available):
        """Test verify doesn't raise for invalid page numbers."""
        # Even with tesseract available, verify should handle invalid input
        assert verify_ocr_result(-1) is False
        assert verify_ocr_result(0) is False
        assert verify_ocr_result(10000) is False

    @patch('paper_chart_qc_worker.ocr.is_tesseract_available')
    def test_verify_ocr_result_does_not_raise_on_valid(self, mock_available):
        """Test verify handles valid page numbers correctly."""
        assert verify_ocr_result(1) is True
        assert verify_ocr_result(100) is True
        assert verify_ocr_result(9999) is True


class TestOCRAvailabilityDetection:
    """Test the OCR availability caching mechanism."""

    @patch('paper_chart_qc_worker.ocr.is_tesseract_available')
    def test_is_tesseract_available_returns_consistent_result(self, mock_available):
        """Test that availability returns consistent cached result."""
        mock_available.return_value = False
        # Multiple calls should return same result
        result1 = is_tesseract_available()
        result2 = is_tesseract_available()
        assert result1 == result2 == False
