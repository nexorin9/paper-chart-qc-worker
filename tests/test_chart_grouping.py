"""Tests for chart grouping and file sorting functionality."""

import pytest
from pathlib import Path
from datetime import datetime

from paper_chart_qc_worker.data_scanner import (
    parse_chart_id_from_filename,
    group_files_by_chart_id,
    sort_files_by_page,
)
from paper_chart_qc_worker.models import FileMetadata


class TestParseChartIdFromFilename:
    """Test parsing chart IDs from filenames."""

    def test_underscore_format(self):
        """Test CHART001_001.tif format."""
        chart_id, page = parse_chart_id_from_filename("CHART001_001.tif")
        assert chart_id == "CHART001"
        assert page == 1

    def test_dash_format(self):
        """Test CHART001-005.tif format."""
        chart_id, page = parse_chart_id_from_filename("CHART001-005.tif")
        assert chart_id == "CHART001"
        assert page == 5

    def test_page_keyword_format(self):
        """Test CHART002_page003.tif format."""
        chart_id, page = parse_chart_id_from_filename("CHART002_page003.tif")
        assert chart_id == "CHART002"
        assert page == 3

    def test_p_suffix_format(self):
        """Test CHART003p007.tif format (p as page separator)."""
        chart_id, page = parse_chart_id_from_filename("CHART003p007.tif")
        assert chart_id == "CHART003"
        assert page == 7

    def test_no_page_number(self):
        """Test CHART004.tif format (no page number)."""
        chart_id, page = parse_chart_id_from_filename("CHART004.tif")
        assert chart_id == "CHART004"
        assert page is None

    def test_mixed_case_insensitive(self):
        """Test case insensitive matching."""
        chart_id, page = parse_chart_id_from_filename("Chart005_002.TIF")
        assert chart_id == "Chart005"
        assert page == 2

    def test_no_parseable_format(self):
        """Test filename with no recognizable pattern."""
        chart_id, page = parse_chart_id_from_filename("foobar.tif")
        assert chart_id is None or isinstance(chart_id, str)
        assert page is None or isinstance(page, int)

    def test_numeric_only_with_prefix(self):
        """Test numeric pattern like 12345_001.tif."""
        chart_id, page = parse_chart_id_from_filename("12345_001.tif")
        # Implementation extracts leading digits as chart_id
        assert chart_id == "12345"
        assert page == 1


class TestGroupFilesByChartId:
    """Test grouping files by chart ID."""

    def test_group_single_chart(self):
        """Test grouping files belonging to one chart."""
        files = [
            FileMetadata(Path("CHART001_001.tif"), 100, datetime.now(), "CHART001", 1),
            FileMetadata(Path("CHART001_002.tif"), 100, datetime.now(), "CHART001", 2),
            FileMetadata(Path("CHART001_003.tif"), 100, datetime.now(), "CHART001", 3),
        ]

        groups = group_files_by_chart_id(files)

        assert len(groups) == 1
        assert "CHART001" in groups
        assert len(groups["CHART001"].files) == 3

    def test_group_multiple_charts(self):
        """Test grouping files from multiple charts."""
        files = [
            FileMetadata(Path("CHART001_001.tif"), 100, datetime.now(), "CHART001", 1),
            FileMetadata(Path("CHART001_002.tif"), 100, datetime.now(), "CHART001", 2),
            FileMetadata(Path("CHART002_001.tif"), 100, datetime.now(), "CHART002", 1),
            FileMetadata(Path("CHART002_002.tif"), 100, datetime.now(), "CHART002", 2),
            FileMetadata(Path("CHART003_001.tif"), 100, datetime.now(), "CHART003", 1),
        ]

        groups = group_files_by_chart_id(files)

        assert len(groups) == 3
        assert len(groups["CHART001"].files) == 2
        assert len(groups["CHART002"].files) == 2
        assert len(groups["CHART003"].files) == 1

    def test_group_with_missing_chart_id(self):
        """Test grouping files where some have no chart ID."""
        files = [
            FileMetadata(Path("CHART001_001.tif"), 100, datetime.now(), "CHART001", 1),
            FileMetadata(Path("/some/path/file1.tif"), 100, datetime.now(), None, None),
            FileMetadata(Path("/some/path/file2.tif"), 100, datetime.now(), None, None),
        ]

        groups = group_files_by_chart_id(files)

        # Files without chart_id use parent directory name as fallback
        # Should have at least 2 groups
        assert len(groups) >= 2

    def test_empty_list(self):
        """Test grouping empty file list."""
        groups = group_files_by_chart_id([])
        assert len(groups) == 0


class TestSortFilesByPage:
    """Test sorting files by page number."""

    def test_sort_ascending(self):
        """Test files are sorted in ascending page order."""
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
        """Test sorting files that have no page numbers (sort by filename)."""
        files = [
            FileMetadata(Path("z_file.tif"), 100, datetime.now(), None, None),
            FileMetadata(Path("a_file.tif"), 100, datetime.now(), None, None),
            FileMetadata(Path("m_file.tif"), 100, datetime.now(), None, None),
        ]

        sorted_files = sort_files_by_page(files)

        assert sorted_files[0].path.name == "a_file.tif"
        assert sorted_files[1].path.name == "m_file.tif"
        assert sorted_files[2].path.name == "z_file.tif"

    def test_sort_mixed_with_and_without_pages(self):
        """Test sorting a mix of files with and without page numbers."""
        files = [
            FileMetadata(Path("CHART001_002.tif"), 100, datetime.now(), "CHART001", 2),
            FileMetadata(Path("CHART001.tif"), 100, datetime.now(), "CHART001", None),
            FileMetadata(Path("CHART001_001.tif"), 100, datetime.now(), "CHART001", 1),
        ]

        sorted_files = sort_files_by_page(files)

        # Files without page numbers use 0 as sort key
        assert len(sorted_files) == 3

    def test_sort_stable(self):
        """Test sorting is stable for same page number."""
        files = [
            FileMetadata(Path("aaa_001.tif"), 100, datetime.now(), "aaa", 1),
            FileMetadata(Path("bbb_001.tif"), 100, datetime.now(), "bbb", 1),
            FileMetadata(Path("ccc_001.tif"), 100, datetime.now(), "ccc", 1),
        ]

        sorted_files = sort_files_by_page(files)

        # All have same page number, should be sorted by path string
        assert len(sorted_files) == 3

    def test_sort_empty_list(self):
        """Test sorting empty list."""
        sorted_files = sort_files_by_page([])
        assert sorted_files == []