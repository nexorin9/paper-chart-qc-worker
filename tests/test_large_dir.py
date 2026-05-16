"""Tests for large directory scanning optimization."""

import pytest
from pathlib import Path
import sys
import os

sys.path.insert(0, str(Path(__file__).parent.parent.parent / 'src'))

from paper_chart_qc_worker.data_scanner import (
    scan_and_group, scan_and_group_lazy, scan_directory
)


class TestLargeDirOptimization:
    """Test large directory scanning optimizations."""

    def test_scan_and_group_lazy_returns_iterator(self):
        """Test that scan_and_group_lazy returns an iterator."""
        samples_dir = Path(__file__).parent.parent.parent / 'data' / 'samples'
        if not samples_dir.exists():
            pytest.skip("Samples directory not found")

        # Should return an iterator
        result = scan_and_group_lazy(str(samples_dir))
        assert hasattr(result, '__iter__')
        assert hasattr(result, '__next__')

    def test_scan_and_group_lazy_yields_tuples(self):
        """Test that scan_and_group_lazy yields (chart_id, ChartFiles) tuples."""
        samples_dir = Path(__file__).parent.parent.parent / 'data' / 'samples'
        if not samples_dir.exists():
            pytest.skip("Samples directory not found")

        from paper_chart_qc_worker.models import ChartFiles

        results = list(scan_and_group_lazy(str(samples_dir)))

        # Each result should be a tuple of (str, ChartFiles)
        for item in results:
            assert isinstance(item, tuple)
            assert len(item) == 2
            chart_id, chart_files = item
            assert isinstance(chart_id, str)
            assert isinstance(chart_files, ChartFiles)

    def test_scan_and_group_lazy_all_charts_found(self):
        """Test that lazy scan finds all charts."""
        samples_dir = Path(__file__).parent.parent.parent / 'data' / 'samples'
        if not samples_dir.exists():
            pytest.skip("Samples directory not found")

        # Get results from both methods
        lazy_results = dict(scan_and_group_lazy(str(samples_dir)))
        normal_result = scan_and_group(str(samples_dir))

        # Should find same number of charts
        assert len(lazy_results) == normal_result.total_charts

        # Each chart should have same files
        for chart_id in lazy_results:
            assert chart_id in normal_result.charts
            lazy_files = set(str(f.path) for f in lazy_results[chart_id].files)
            normal_files = set(str(f.path) for f in normal_result.charts[chart_id].files)
            assert lazy_files == normal_files

    def test_scan_and_group_handles_empty_dir(self):
        """Test that scan_and_group handles empty directory."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            result = scan_and_group(tmpdir)
            assert result.total_charts == 0
            assert result.total_files == 0

    def test_scan_directory_file_counting(self):
        """Test that scan_directory correctly counts files."""
        samples_dir = Path(__file__).parent.parent.parent / 'data' / 'samples'
        if not samples_dir.exists():
            pytest.skip("Samples directory not found")

        paths = scan_directory(str(samples_dir), recursive=True)
        assert len(paths) > 0  # Should find some files

        # Count expected files manually from directory structure
        total_expected = 0
        for root, dirs, files in os.walk(samples_dir):
            for f in files:
                if f.lower().endswith(('.png', '.jpg', '.jpeg', '.tif', '.tiff')):
                    total_expected += 1

        assert len(paths) == total_expected


class TestMemoryOptimization:
    """Test memory optimization aspects."""

    def test_lazy_mode_does_not_accumulate_all_paths(self):
        """Test that lazy mode processes without accumulating all paths at once."""
        # The lazy iterator should yield charts one at a time
        # without building a complete list in memory
        samples_dir = Path(__file__).parent.parent.parent / 'data' / 'samples'
        if not samples_dir.exists():
            pytest.skip("Samples directory not found")

        # Create iterator
        iterator = scan_and_group_lazy(str(samples_dir))

        # Should be able to get first result without processing all
        first_result = next(iterator)
        assert first_result is not None
        chart_id, chart_files = first_result
        assert isinstance(chart_id, str)
        assert len(chart_files.files) > 0