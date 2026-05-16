"""Unit tests for MissingPageDetector."""

import pytest
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock

from paper_chart_qc_worker.models import FileMetadata, MissingPageResult
from paper_chart_qc_worker.missing_page_detector import (
    MissingPageDetector,
    detect_missing_by_count,
)


class TestMissingPageDetector:
    """Test cases for MissingPageDetector class."""

    def test_detect_missing_by_count_no_missing(self):
        """Test detection when no pages are missing."""
        detector = MissingPageDetector()
        files = [
            _make_file("chart001_page_1.tif", 1),
            _make_file("chart001_page_2.tif", 2),
            _make_file("chart001_page_3.tif", 3),
        ]
        result = detector.detect_missing_by_count("chart001", 3, files)
        assert result.chart_id == "chart001"
        assert result.expected_count == 3
        assert result.actual_count == 3
        assert result.missing_pages == []
        assert result.has_page_numbers is True
        assert result.is_missing is False

    def test_detect_missing_by_count_with_missing(self):
        """Test detection when pages are missing."""
        detector = MissingPageDetector()
        files = [
            _make_file("chart001_page_1.tif", 1),
            _make_file("chart001_page_2.tif", 2),
            # page 3 missing
            _make_file("chart001_page_4.tif", 4),
            # page 5 missing
            _make_file("chart001_page_6.tif", 6),
        ]
        result = detector.detect_missing_by_count("chart001", 6, files)
        assert result.missing_pages == [3, 5]
        assert result.is_missing is True

    def test_detect_missing_by_count_partial_no_page_numbers(self):
        """Test detection when expected > actual but no page numbers."""
        detector = MissingPageDetector()
        files = [
            _make_file("chart001_001.tif", None),
            _make_file("chart001_002.tif", None),
        ]
        result = detector.detect_missing_by_count("chart001", 5, files)
        assert result.actual_count == 2
        assert result.expected_count == 5
        assert result.missing_pages == [3, 4, 5]
        assert result.has_page_numbers is False

    def test_detect_from_config(self):
        """Test detection using configuration."""
        detector = MissingPageDetector({"chart001": 5})
        files = [
            _make_file("chart001_page_1.tif", 1),
            _make_file("chart001_page_2.tif", 2),
        ]
        result = detector.detect_from_config("chart001", files)
        assert result.missing_pages == [3, 4, 5]

    def test_detect_from_config_key_error(self):
        """Test KeyError when chart_id not in config."""
        detector = MissingPageDetector()
        files = [_make_file("chart001.tif")]
        with pytest.raises(KeyError):
            detector.detect_from_config("chart001", files)

    def test_set_expected_pages(self):
        """Test updating expected pages configuration."""
        detector = MissingPageDetector({"chart001": 3})
        assert detector.expected_pages_config["chart001"] == 3
        detector.set_expected_pages({"chart001": 10, "chart002": 5})
        assert detector.expected_pages_config["chart001"] == 10
        assert detector.expected_pages_config["chart002"] == 5

    def test_has_page_numbers_true(self):
        """Test has_page_numbers when files have page numbers."""
        detector = MissingPageDetector()
        files = [
            _make_file("chart001_page_1.tif", 1),
            _make_file("chart001_page_2.tif", 2),
        ]
        result = detector.detect_missing_by_count("chart001", 2, files)
        assert result.has_page_numbers is True

    def test_has_page_numbers_false(self):
        """Test has_page_numbers when files lack page numbers."""
        detector = MissingPageDetector()
        files = [
            _make_file("chart001.tif"),
            _make_file("chart001.tif"),
        ]
        result = detector.detect_missing_by_count("chart001", 2, files)
        assert result.has_page_numbers is False

    def test_actual_count_less_than_expected(self):
        """Test when actual < expected."""
        detector = MissingPageDetector()
        files = [_make_file("chart001.tif")]
        result = detector.detect_missing_by_count("chart001", 5, files)
        assert result.actual_count == 1
        assert result.expected_count == 5
        assert result.missing_pages == [2, 3, 4, 5]

    def test_actual_count_greater_than_expected(self):
        """Test when actual > expected (extra pages)."""
        detector = MissingPageDetector()
        files = [
            _make_file("chart001_page_1.tif", 1),
            _make_file("chart001_page_2.tif", 2),
            _make_file("chart001_page_3.tif", 3),
            _make_file("chart001_page_4.tif", 4),
            _make_file("chart001_page_5.tif", 5),
        ]
        result = detector.detect_missing_by_count("chart001", 3, files)
        assert result.missing_pages == []
        assert result.is_missing is False

    def test_missing_at_end(self):
        """Test missing pages at end of document."""
        detector = MissingPageDetector()
        files = [
            _make_file("chart001_page_1.tif", 1),
            _make_file("chart001_page_2.tif", 2),
            _make_file("chart001_page_3.tif", 3),
        ]
        result = detector.detect_missing_by_count("chart001", 6, files)
        assert result.missing_pages == [4, 5, 6]

    def test_missing_in_middle(self):
        """Test missing pages in middle of document."""
        detector = MissingPageDetector()
        files = [
            _make_file("chart001_page_1.tif", 1),
            _make_file("chart001_page_2.tif", 2),
            _make_file("chart001_page_5.tif", 5),
            _make_file("chart001_page_6.tif", 6),
        ]
        result = detector.detect_missing_by_count("chart001", 6, files)
        assert result.missing_pages == [3, 4]

    def test_empty_file_list(self):
        """Test with empty file list."""
        detector = MissingPageDetector()
        result = detector.detect_missing_by_count("chart001", 5, [])
        assert result.actual_count == 0
        assert result.expected_count == 5
        assert result.missing_pages == [1, 2, 3, 4, 5]


class TestExtractPageNumber:
    """Test cases for page number extraction."""

    def test_underscore_page_format(self):
        """Test _page_ format."""
        assert MissingPageDetector.extract_page_number("chart001_page_5.tif") == 5
        assert MissingPageDetector.extract_page_number("CHART001_PAGE_10.TIF") == 10

    def test_underscore_p_format(self):
        """Test _p format."""
        assert MissingPageDetector.extract_page_number("chart001_p3.png") == 3

    def test_chart_id_numeric_format(self):
        """Test chart ID with numeric format."""
        assert MissingPageDetector.extract_page_number("CHART001_5.jpg") == 5
        assert MissingPageDetector.extract_page_number("chart002_12.png") == 12

    def test_numeric_suffix_format(self):
        """Test numeric suffix format."""
        assert MissingPageDetector.extract_page_number("scan_03.tiff") == 3
        assert MissingPageDetector.extract_page_number("image_99.jpg") == 99

    def test_no_page_number(self):
        """Test filename without page number."""
        assert MissingPageDetector.extract_page_number("chart001.tif") is None
        assert MissingPageDetector.extract_page_number("scan.tif") is None

    def test_invalid_page_number(self):
        """Test with page number that seems invalid."""
        assert MissingPageDetector.extract_page_number("chart001_0.tif") is None


class TestInferMissingRanges:
    """Test cases for range inference."""

    def test_single_pages(self):
        """Test single page missing."""
        assert MissingPageDetector.infer_missing_ranges([3, 5, 7]) == ["3", "5", "7"]

    def test_consecutive_pages(self):
        """Test consecutive missing pages become range."""
        assert MissingPageDetector.infer_missing_ranges([3, 4, 5]) == ["3-5"]

    def test_mixed_pages(self):
        """Test mixed single and range."""
        assert MissingPageDetector.infer_missing_ranges([1, 2, 3, 5, 7, 8, 10]) == ["1-3", "5", "7-8", "10"]

    def test_empty_list(self):
        """Test empty list."""
        assert MissingPageDetector.infer_missing_ranges([]) == []

    def test_single_page_only(self):
        """Test single page only."""
        assert MissingPageDetector.infer_missing_ranges([5]) == ["5"]

    def test_full_range(self):
        """Test full range."""
        assert MissingPageDetector.infer_missing_ranges([1, 2, 3, 4, 5]) == ["1-5"]


class TestStandaloneFunction:
    """Test cases for standalone detect_missing_by_count function."""

    def test_standalone_function(self):
        """Test standalone function works correctly."""
        files = [
            _make_file("chart001_page_1.tif", 1),
            _make_file("chart001_page_2.tif", 2),
        ]
        result = detect_missing_by_count("chart001", 4, files)
        assert result.chart_id == "chart001"
        assert result.missing_pages == [3, 4]


class TestBackwardsCompatibility:
    """Test backward compatibility with detect_missing_pages alias."""

    def test_detect_missing_pages_alias(self):
        """Test detect_missing_pages is an alias for detect_missing_by_count."""
        detector = MissingPageDetector()
        files = [
            _make_file("chart001_page_1.tif", 1),
            _make_file("chart001_page_2.tif", 2),
        ]
        result1 = detector.detect_missing_by_count("chart001", 3, files)
        result2 = detector.detect_missing_pages("chart001", files, 3)
        assert result1.chart_id == result2.chart_id
        assert result1.missing_pages == result2.missing_pages


def _make_file(filename: str, page_number: int = None) -> FileMetadata:
    """Helper to create FileMetadata for testing."""
    return FileMetadata(
        path=Path(filename),
        size=1024,
        modified_time=datetime.now(),
        chart_id="chart001",
        page_number=page_number,
    )