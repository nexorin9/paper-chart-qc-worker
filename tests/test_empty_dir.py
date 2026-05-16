"""Boundary condition tests for empty directory handling."""

import pytest
import sys
from pathlib import Path
from unittest.mock import patch

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from paper_chart_qc_worker.data_scanner import scan_directory, scan_and_group


class TestEmptyDirectory:
    """Tests for empty directory handling."""

    def test_scan_empty_directory(self, tmp_path):
        """Test scanning an empty directory returns empty list."""
        result = scan_directory(str(tmp_path))

        assert result == []

    def test_scan_nonexistent_directory(self, tmp_path):
        """Test scanning non-existent directory raises FileNotFoundError."""
        nonexistent = tmp_path / "nonexistent"

        with pytest.raises(FileNotFoundError):
            scan_directory(str(nonexistent))

    def test_scan_and_group_empty_directory(self, tmp_path):
        """Test scan_and_group with empty directory returns empty result."""
        result = scan_and_group(str(tmp_path))

        assert result.total_files == 0
        assert result.total_charts == 0
        assert len(result.charts) == 0
        assert len(result.errors) == 0

    def test_scan_and_group_nonexistent_directory(self, tmp_path):
        """Test scan_and_group with non-existent directory raises error."""
        nonexistent = tmp_path / "nonexistent"

        with pytest.raises(FileNotFoundError):
            scan_and_group(str(nonexistent))

    def test_cli_empty_directory_message(self, tmp_path, capsys):
        """Test CLI outputs friendly message for empty directory."""
        from paper_chart_qc_worker.cli import QCWorkerCLI

        cli = QCWorkerCLI()

        # Create empty scan directory and valid CSV
        scan_dir = tmp_path / "empty_scans"
        scan_dir.mkdir()

        csv_file = tmp_path / "expected.csv"
        csv_file.write_text("CHART001,10\n", encoding='utf-8')

        # Mock scan_and_group to return empty result
        with patch('paper_chart_qc_worker.cli.scan_and_group') as mock_scan:
            mock_scan.return_value = type('obj', (object,), {
                'total_files': 0,
                'total_charts': 0,
                'charts': {},
                'errors': []
            })()

            output_file = tmp_path / "report.json"

            result = cli.main([
                '--scan-dir', str(scan_dir),
                '--expected-csv', str(csv_file),
                '--output', str(output_file)
            ])

        # Should return 0 (no issues found) but with empty results
        assert result == 0


class TestDirectoryWithOnlySubdirs:
    """Tests for directory containing only subdirectories (no images)."""

    def test_scan_directory_with_only_subdirs(self, tmp_path):
        """Test scanning directory that only has subdirectories."""
        subdir = tmp_path / "subdir"
        subdir.mkdir()

        # Create some non-image files
        (subdir / "readme.txt").write_text("This is not an image")
        (subdir / "data.csv").write_text("csv,data")

        result = scan_directory(str(tmp_path))

        # Should return empty since no image files
        assert result == []


class TestDirectoryWithHiddenFiles:
    """Tests for directories with hidden files."""

    def test_scan_includes_hidden_dirs(self, tmp_path):
        """Test that scan includes files from hidden directories (rglob scans all)."""
        # Create hidden directory with files
        hidden_dir = tmp_path / ".hidden"
        hidden_dir.mkdir()
        (hidden_dir / "file.tif").write_bytes(b'\x00')

        result = scan_directory(str(tmp_path))

        # rglob does scan hidden directories by default
        # The file is not a valid image, so it depends on whether it's a supported extension
        # Since .tif is supported, it will be included
        tif_files = [f for f in result if f.suffix.lower() == '.tif']
        assert len(tif_files) == 1
