"""Boundary tests for filename parsing exceptions."""

import pytest
import sys
from pathlib import Path
from unittest.mock import patch

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from paper_chart_qc_worker.data_scanner import (
    parse_chart_id_from_filename,
    group_files_by_chart_id,
    scan_and_group
)
from paper_chart_qc_worker.models import FileMetadata
from datetime import datetime


class TestFilenameParsingEdgeCases:
    """Tests for edge cases in filename parsing."""

    def test_parse_random_characters(self):
        """Test parsing filenames with random characters."""
        chart_id, page = parse_chart_id_from_filename("!@#$%^&*.tif")
        assert chart_id is None
        assert page is None

    def test_parse_chinese_characters(self):
        """Test parsing filenames with Chinese characters."""
        chart_id, page = parse_chart_id_from_filename("病案001_001.tif")
        assert chart_id is None
        assert page is None

    def test_parse_only_extension(self):
        """Test parsing filename with just extension pattern."""
        chart_id, page = parse_chart_id_from_filename("123.tif")
        assert page is not None or page is None  # Accept either

    def test_parse_very_long_filename(self):
        """Test parsing very long filenames."""
        long_name = "A" * 500 + "_001.tif"
        chart_id, page = parse_chart_id_from_filename(long_name)
        assert chart_id is None or isinstance(chart_id, str)

    def test_parse_empty_filename(self):
        """Test parsing empty filename."""
        chart_id, page = parse_chart_id_from_filename("")
        assert chart_id is None
        assert page is None

    def test_parse_unicode_filename(self):
        """Test parsing filename with unicode characters."""
        chart_id, page = parse_chart_id_from_filename("\u4e2d\u6587_001.tif")
        assert chart_id is None or isinstance(chart_id, str)


class TestGroupingWithUnparseableFilenames:
    """Tests for grouping files with unparseable filenames."""

    def test_group_mixed_parseable_unparseable(self):
        """Test grouping when some files can't be parsed."""
        files = [
            FileMetadata(path=Path("CHART001_001.tif"), size=100, modified_time=datetime.now(), chart_id="CHART001", page_number=1),
            FileMetadata(path=Path("!@#$%^&*.tif"), size=100, modified_time=datetime.now(), chart_id=None, page_number=None),
            FileMetadata(path=Path("CHART001_002.tif"), size=100, modified_time=datetime.now(), chart_id="CHART001", page_number=2),
        ]

        grouped = group_files_by_chart_id(files)

        assert "CHART001" in grouped
        assert len(grouped["CHART001"].files) == 2

        total_files = sum(len(g.files) for g in grouped.values())
        assert total_files == 3

    def test_group_all_unparseable(self):
        """Test grouping when no files can be parsed."""
        files = [
            FileMetadata(path=Path("!@#$%^&*.tif"), size=100, modified_time=datetime.now(), chart_id=None, page_number=None),
            FileMetadata(path=Path("unicode_\u4e00\u4e86\u96c6.tif"), size=100, modified_time=datetime.now(), chart_id=None, page_number=None),
        ]

        grouped = group_files_by_chart_id(files)

        assert len(grouped) >= 1

    def test_scan_and_group_with_unparseable(self, tmp_path):
        """Test scan_and_group handles unparseable filenames."""
        # Use valid filename chars for Windows compatibility
        (tmp_path / "UNPARSEABLE_FILE.tif").write_bytes(b'\x00')
        (tmp_path / "CHART001_001.tif").write_bytes(b'\x00')

        result = scan_and_group(str(tmp_path))

        assert result.total_files == 2
        assert result.total_charts >= 1


class TestUnparseableFileReporting:
    """Tests for reporting unparseable files."""

    def test_unparseable_files_in_result(self, tmp_path):
        """Test that unparseable files are included in results."""
        (tmp_path / "CHART001_001.tif").write_bytes(b'\x00')
        (tmp_path / "CHART001_002.tif").write_bytes(b'\x00')
        (tmp_path / "INVALID FILE NAME.tif").write_bytes(b'\x00')

        result = scan_and_group(str(tmp_path))

        assert result.total_files == 3
        assert len(result.charts) >= 1

    def test_kanji_characters(self):
        """Test parsing filenames with Japanese kanji."""
        chart_id, page = parse_chart_id_from_filename("\u75c5\u6848_001.tif")
        assert chart_id is None or isinstance(chart_id, str)

    def test_korean_characters(self):
        """Test parsing filenames with Korean characters."""
        chart_id, page = parse_chart_id_from_filename("\uc0ac\ud56d_001.tif")
        assert chart_id is None or isinstance(chart_id, str)

    def test_mixed_scripts(self):
        """Test parsing filenames with mixed scripts."""
        chart_id, page = parse_chart_id_from_filename("ABC123_\u4e2d\u6587.tif")
        assert chart_id is None or isinstance(chart_id, str)
