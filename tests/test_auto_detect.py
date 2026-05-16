"""Tests for auto_detect module (task 11)."""

import pytest
from pathlib import Path
from datetime import datetime
from unittest.mock import patch, MagicMock

from paper_chart_qc_worker.models import FileMetadata, MissingPageResult
from paper_chart_qc_worker.auto_detect import (
    AutoMissingPageDetector,
    auto_detect_missing_pages,
)


def make_file(path_str: str, page_number: int = None) -> FileMetadata:
    """Helper to create FileMetadata for testing."""
    return FileMetadata(
        path=Path(path_str),
        size=1024,
        modified_time=datetime.now(),
        chart_id=None,
        page_number=page_number,
    )


class TestAutoMissingPageDetector:
    """Test suite for AutoMissingPageDetector."""

    def test_init(self):
        """Test detector initialization."""
        config = {"CHART001": 10}
        detector = AutoMissingPageDetector(config)
        assert detector.expected_pages_config == config

    def test_init_empty_config(self):
        """Test detector with empty config."""
        detector = AutoMissingPageDetector()
        assert detector.expected_pages_config == {}

    def test_set_expected_pages(self):
        """Test updating expected pages config."""
        detector = AutoMissingPageDetector()
        config = {"CHART001": 10, "CHART002": 20}
        detector.set_expected_pages(config)
        assert detector.expected_pages_config == config


class TestFilenameBasedDetection:
    """Tests for filename-based detection (primary strategy)."""

    def test_detect_with_page_numbers_in_filenames(self):
        """Test detection when all files have page numbers in filenames."""
        config = {"CHART001": 10}
        detector = AutoMissingPageDetector(config)

        # Files with page numbers in names, missing pages 3 and 7
        files = [
            make_file("CHART001_page_01.tif"),
            make_file("CHART001_page_02.tif"),
            # page 3 missing
            make_file("CHART001_page_04.tif"),
            make_file("CHART001_page_05.tif"),
            make_file("CHART001_page_06.tif"),
            # page 7 missing
            make_file("CHART001_page_08.tif"),
            make_file("CHART001_page_09.tif"),
            make_file("CHART001_page_10.tif"),
        ]

        result = detector.detect("CHART001", files, 10)

        assert result.chart_id == "CHART001"
        assert result.expected_count == 10
        assert result.actual_count == 8
        assert result.missing_pages == [3, 7]
        assert result.has_page_numbers is True

    def test_detect_partial_page_numbers_in_filenames(self):
        """Test detection when some files have page numbers."""
        config = {"CHART001": 10}
        detector = AutoMissingPageDetector(config)

        # Only some files have page numbers - should fall back to count
        files = [
            make_file("CHART001_page_01.tif"),
            make_file("CHART001_page_02.tif"),
            make_file("random_name.tif"),  # No page number
            make_file("image.tif"),
        ]

        result = detector.detect("CHART001", files, 10)

        assert result.chart_id == "CHART001"
        assert result.actual_count == 4
        assert result.expected_count == 10
        # Should be count-based since not all files have page numbers
        assert result.missing_pages == [5, 6, 7, 8, 9, 10]
        assert result.has_page_numbers is False


class TestCountBasedDetection:
    """Tests for count-based detection (fallback strategy)."""

    def test_detect_count_based_no_missing(self):
        """Test count-based when no pages are missing."""
        config = {"CHART001": 5}
        detector = AutoMissingPageDetector(config)

        files = [
            make_file("image01.tif"),
            make_file("image02.tif"),
            make_file("image03.tif"),
            make_file("image04.tif"),
            make_file("image05.tif"),
        ]

        result = detector.detect("CHART001", files, 5)

        assert result.chart_id == "CHART001"
        assert result.expected_count == 5
        assert result.actual_count == 5
        assert result.missing_pages == []

    def test_detect_count_based_with_missing(self):
        """Test count-based when pages are missing."""
        config = {"CHART001": 10}
        detector = AutoMissingPageDetector(config)

        files = [
            make_file("image01.tif"),
            make_file("image02.tif"),
            make_file("image03.tif"),
            # pages 4-10 missing
        ]

        result = detector.detect("CHART001", files, 10)

        assert result.chart_id == "CHART001"
        assert result.expected_count == 10
        assert result.actual_count == 3
        assert result.missing_pages == [4, 5, 6, 7, 8, 9, 10]


class TestOcrFallback:
    """Tests for OCR fallback (when tesseract is available)."""

    @patch("paper_chart_qc_worker.auto_detect.is_tesseract_available")
    def test_detect_with_ocr_fallback(self, mock_available):
        """Test detection falls back to OCR when filename has no page numbers."""
        mock_available.return_value = True

        config = {"CHART001": 5}
        detector = AutoMissingPageDetector(config)
        detector._ocr_available = True

        # Files without page numbers in names
        files = [
            make_file("scan_001.tif"),
            make_file("scan_002.tif"),
            make_file("scan_003.tif"),
            make_file("scan_004.tif"),
            make_file("scan_005.tif"),
        ]

        # Mock OCR to return page numbers
        with patch(
            "paper_chart_qc_worker.auto_detect.detect_page_number_via_ocr"
        ) as mock_ocr:
            # OCR finds page numbers 1, 2, 4, 5 - missing page 3
            mock_ocr.side_effect = [1, 2, None, 4, 5]

            result = detector.detect("CHART001", files, 5)

            assert result.chart_id == "CHART001"
            assert result.expected_count == 5
            assert result.actual_count == 5

    @patch("paper_chart_qc_worker.auto_detect.is_tesseract_available")
    def test_detect_skips_ocr_when_not_available(self, mock_available):
        """Test detection skips OCR when tesseract is not available."""
        mock_available.return_value = False

        config = {"CHART001": 5}
        detector = AutoMissingPageDetector(config)
        detector._ocr_available = False

        files = [
            make_file("no_page_num.tif"),
            make_file("another.tif"),
        ]

        result = detector.detect("CHART001", files, 5)

        assert result.has_page_numbers is False
        assert result.actual_count == 2
        assert result.missing_pages == [3, 4, 5]


class TestAutoDetectMissingPagesFunction:
    """Tests for the standalone auto_detect_missing_pages function."""

    def test_function_raises_on_missing_chart_id(self):
        """Test that function raises KeyError for unknown chart ID."""
        config = {"KNOWN_CHART": 10}

        with pytest.raises(KeyError, match="KNOWN_CHART"):
            auto_detect_missing_pages("UNKNOWN_CHART", [], config)

    def test_function_with_complete_files(self):
        """Test function with all pages present."""
        config = {"CHART001": 5}
        files = [
            make_file("page_1.tif"),
            make_file("page_2.tif"),
            make_file("page_3.tif"),
            make_file("page_4.tif"),
            make_file("page_5.tif"),
        ]

        result = auto_detect_missing_pages("CHART001", files, config)

        assert result.chart_id == "CHART001"
        assert result.missing_pages == []
        assert result.is_missing is False

    def test_function_with_missing_files(self):
        """Test function with missing pages."""
        config = {"CHART001": 5}
        files = [
            make_file("page_1.tif"),
            make_file("page_2.tif"),
            # pages 3, 4, 5 missing
        ]

        result = auto_detect_missing_pages("CHART001", files, config)

        assert result.chart_id == "CHART001"
        assert result.missing_pages == [3, 4, 5]
        assert result.is_missing is True


class TestEdgeCases:
    """Test edge cases."""

    def test_empty_file_list(self):
        """Test detection with no files."""
        config = {"CHART001": 5}
        detector = AutoMissingPageDetector(config)

        result = detector.detect("CHART001", [], 5)

        assert result.chart_id == "CHART001"
        assert result.expected_count == 5
        assert result.actual_count == 0
        assert result.missing_pages == [1, 2, 3, 4, 5]
        assert result.has_page_numbers is False

    def test_more_files_than_expected(self):
        """Test detection when there are more files than expected."""
        config = {"CHART001": 3}
        detector = AutoMissingPageDetector(config)

        files = [
            make_file("CHART001_page_01.tif"),
            make_file("CHART001_page_02.tif"),
            make_file("CHART001_page_03.tif"),
            make_file("CHART001_page_04.tif"),
            make_file("CHART001_page_05.tif"),
        ]

        result = detector.detect("CHART001", files, 3)

        assert result.chart_id == "CHART001"
        assert result.actual_count == 5
        assert result.expected_count == 3
        # No missing pages when we have more than expected
        assert result.missing_pages == []

    def test_expected_count_zero(self):
        """Test detection with zero expected pages."""
        config = {"CHART001": 0}
        detector = AutoMissingPageDetector(config)

        files = [make_file("any.tif")]

        result = detector.detect("CHART001", files, 0)

        assert result.actual_count == 1
        # When expected is 0 and we have files, no missing can be determined


class TestOcrAvailableProperty:
    """Tests for OCR availability property."""

    @patch("paper_chart_qc_worker.auto_detect.is_tesseract_available")
    def test_ocr_available_property(self, mock_available):
        """Test OCR availability property."""
        mock_available.return_value = True
        detector = AutoMissingPageDetector()
        assert detector.ocr_available is True

        mock_available.return_value = False
        detector = AutoMissingPageDetector()
        assert detector.ocr_available is False