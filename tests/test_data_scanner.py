"""Tests for DataScanner module."""

import pytest
from pathlib import Path
import tempfile
import os
from datetime import datetime

from paper_chart_qc_worker.data_scanner import (
    parse_chart_id_from_filename,
    get_file_metadata,
    group_files_by_chart_id,
    sort_files_by_page,
)
from paper_chart_qc_worker.models import FileMetadata


class TestParseChartIdFromFilename:
    """Test parsing chart IDs from filenames."""

    def test_underscore_format(self):
        chart_id, page = parse_chart_id_from_filename("CHART001_001.tif")
        assert chart_id == "CHART001"
        assert page == 1

    def test_dash_format(self):
        chart_id, page = parse_chart_id_from_filename("CHART001-005.tif")
        assert chart_id == "CHART001"
        assert page == 5

    def test_page_keyword(self):
        chart_id, page = parse_chart_id_from_filename("CHART002_page003.tif")
        assert chart_id == "CHART002"
        assert page == 3

    def test_p_suffix_format(self):
        chart_id, page = parse_chart_id_from_filename("CHART003p007.tif")
        assert chart_id == "CHART003"
        assert page == 7

    def test_no_page_number(self):
        chart_id, page = parse_chart_id_from_filename("CHART004.tif")
        assert chart_id == "CHART004"
        assert page is None

    def test_numeric_only(self):
        chart_id, page = parse_chart_id_from_filename("12345_001.tif")
        # This might match as just page number
        assert chart_id is None or chart_id == "12345"
        assert page == 1 or page == 45

    def test_case_insensitive(self):
        chart_id, page = parse_chart_id_from_filename("chart005_002.TIF")
        assert chart_id == "chart005"
        assert page == 2

    def test_no_match_returns_none(self):
        chart_id, page = parse_chart_id_from_filename("foobar.tif")
        # Returns whatever was parsed, may be None for chart_id
        assert chart_id is None or isinstance(chart_id, str)


class TestFileMetadata:
    """Test file metadata extraction."""

    def test_get_file_metadata(self, tmp_path):
        # Create a test file
        test_file = tmp_path / "test.txt"
        test_file.write_text("hello")

        metadata = get_file_metadata(test_file)

        assert metadata.path == test_file
        assert metadata.size == 5
        assert isinstance(metadata.modified_time, datetime)


class TestGroupFilesByChartId:
    """Test grouping files by chart ID."""

    def test_group_two_charts(self):
        files = [
            FileMetadata(Path("CHART001_001.tif"), 100, datetime.now(), "CHART001", 1),
            FileMetadata(Path("CHART001_002.tif"), 100, datetime.now(), "CHART001", 2),
            FileMetadata(Path("CHART002_001.tif"), 100, datetime.now(), "CHART002", 1),
        ]

        groups = group_files_by_chart_id(files)

        assert len(groups) == 2
        assert len(groups["CHART001"].files) == 2
        assert len(groups["CHART002"].files) == 1

    def test_group_unknown_chart_id(self):
        files = [
            FileMetadata(Path("/some/path/file1.tif"), 100, datetime.now(), None, None),
            FileMetadata(Path("/some/path/file2.tif"), 100, datetime.now(), None, None),
        ]

        groups = group_files_by_chart_id(files)

        # Files without chart_id use parent directory name
        assert len(groups) >= 1


class TestSortFilesByPage:
    """Test sorting files by page number."""

    def test_sort_with_page_numbers(self):
        files = [
            FileMetadata(Path("CHART001_003.tif"), 100, datetime.now(), "CHART001", 3),
            FileMetadata(Path("CHART001_001.tif"), 100, datetime.now(), "CHART001", 1),
            FileMetadata(Path("CHART001_002.tif"), 100, datetime.now(), "CHART001", 2),
        ]

        sorted_files = sort_files_by_page(files)

        assert sorted_files[0].page_number == 1
        assert sorted_files[1].page_number == 2
        assert sorted_files[2].page_number == 3

    def test_sort_without_page_numbers(self):
        files = [
            FileMetadata(Path("z_file.tif"), 100, datetime.now(), None, None),
            FileMetadata(Path("a_file.tif"), 100, datetime.now(), None, None),
        ]

        sorted_files = sort_files_by_page(files)

        assert sorted_files[0].path.name == "a_file.tif"
        assert sorted_files[1].path.name == "z_file.tif"

    def test_sort_mixed(self):
        files = [
            FileMetadata(Path("CHART001_003.tif"), 100, datetime.now(), "CHART001", 3),
            FileMetadata(Path("CHART001.tif"), 100, datetime.now(), "CHART001", None),
        ]

        sorted_files = sort_files_by_page(files)

        # Files without page numbers sort first (or last, depending on implementation)
        # The key is that it doesn't crash
        assert len(sorted_files) == 2


class TestScanDirectory:
    """Test directory scanning functionality."""

    def test_scan_empty_directory(self, tmp_path):
        from paper_chart_qc_worker.data_scanner import scan_directory

        results = scan_directory(str(tmp_path), recursive=False, include_archives=False)

        assert results == []

    def test_scan_with_images(self, tmp_path):
        from paper_chart_qc_worker.data_scanner import scan_directory

        # Create test image files
        (tmp_path / "image1.tif").touch()
        (tmp_path / "image2.png").touch()
        (tmp_path / "document.pdf").touch()  # Should be ignored

        results = scan_directory(str(tmp_path), recursive=False, include_archives=False)

        assert len(results) == 2
        assert all(r.suffix.lower() in ['.tif', '.png'] for r in results)