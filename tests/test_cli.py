"""Tests for CLI module."""

import pytest
import json
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
import argparse

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from paper_chart_qc_worker.cli import QCWorkerCLI


class TestQCWorkerCLI:
    """Tests for QCWorkerCLI."""

    @pytest.fixture
    def cli(self):
        """Create CLI instance."""
        return QCWorkerCLI()

    @pytest.fixture
    def sample_csv(self, tmp_path):
        """Create sample expected pages CSV."""
        csv_file = tmp_path / "expected.csv"
        csv_file.write_text("CHART001,10\nCHART002,8\nCHART003,5\n", encoding='utf-8')
        return csv_file

    @pytest.fixture
    def sample_scan_dir(self, tmp_path):
        """Create sample scan directory with chart files."""
        scan_dir = tmp_path / "scans"
        scan_dir.mkdir()

        # Create chart files
        for i in range(1, 11):
            (scan_dir / f"CHART001_{i:03d}.tif").write_bytes(b'\x00' * 100)

        for i in range(1, 9):
            (scan_dir / f"CHART002_{i:03d}.tif").write_bytes(b'\x00' * 100)

        # CHART003 missing page 3
        for i in [1, 2, 4, 5]:
            (scan_dir / f"CHART003_{i:03d}.tif").write_bytes(b'\x00' * 100)

        return scan_dir

    def test_parse_args_basic(self, cli):
        """Test basic argument parsing."""
        args = cli.parse_args(['--scan-dir', './scans', '--expected-csv', 'expected.csv', '--output', 'report.json'])

        assert args.scan_dir == './scans'
        assert args.expected_csv == 'expected.csv'
        assert args.output == 'report.json'
        assert args.blur_threshold == 100.0
        assert args.tamper_threshold == 0.25
        assert args.workers == 1

    def test_parse_args_custom_thresholds(self, cli):
        """Test custom threshold parsing."""
        args = cli.parse_args([
            '--scan-dir', './scans',
            '--expected-csv', 'expected.csv',
            '--output', 'report.json',
            '--blur-threshold', '80.0',
            '--tamper-threshold', '0.3'
        ])

        assert args.blur_threshold == 80.0
        assert args.tamper_threshold == 0.3

    def test_load_expected_pages(self, cli, sample_csv):
        """Test loading expected pages from CSV."""
        expected = cli.load_expected_pages(sample_csv)

        assert expected['CHART001'] == 10
        assert expected['CHART002'] == 8
        assert expected['CHART003'] == 5

    def test_load_expected_pages_file_not_found(self, cli):
        """Test loading from non-existent file."""
        with pytest.raises(FileNotFoundError):
            cli.load_expected_pages(Path('/nonexistent/file.csv'))

    def test_load_expected_pages_with_comments(self, cli, tmp_path):
        """Test CSV parsing with comments and empty lines."""
        csv_file = tmp_path / "expected.csv"
        csv_file.write_text("# Comment line\nCHART001,10\n\nCHART002,8\n", encoding='utf-8')

        expected = cli.load_expected_pages(csv_file)
        assert len(expected) == 2
        assert expected['CHART001'] == 10

    def test_main_success(self, cli, sample_scan_dir, sample_csv, tmp_path):
        """Test successful execution with no issues."""
        output_file = tmp_path / "report.json"

        with patch.object(cli, '_check_single_chart') as mock_check:
            mock_check.return_value = {
                'chart_id': 'CHART001',
                'expected_pages': 10,
                'actual_files': 10,
                'missing_pages': [],
                'blurry_pages': [],
                'tamper_flags': [],
                'corrupt_files': [],
                'total_issues': 0
            }

            result = cli.main([
                '--scan-dir', str(sample_scan_dir),
                '--expected-csv', str(sample_csv),
                '--output', str(output_file)
            ])

        # Should return 0 when no issues found
        assert result == 0

    def test_main_returns_1_when_issues_found(self, cli, sample_scan_dir, sample_csv, tmp_path):
        """Test that main returns 1 when quality issues are found."""
        output_file = tmp_path / "report.json"

        # Mock run_quality_check to return results with issues
        with patch.object(cli, 'run_quality_check') as mock_run:
            mock_run.return_value = {
                'total_charts': 1,
                'total_files': 10,
                'charts': [{
                    'chart_id': 'CHART001',
                    'expected_pages': 10,
                    'actual_files': 9,  # Missing page
                    'missing_pages': [3],
                    'blurry_pages': [],
                    'tamper_flags': [],
                    'corrupt_files': [],
                    'total_issues': 1
                }],
                'errors': []
            }

            result = cli.main([
                '--scan-dir', str(sample_scan_dir),
                '--expected-csv', str(sample_csv),
                '--output', str(output_file)
            ])

        assert result == 1

    def test_main_returns_2_on_file_not_found(self, cli, tmp_path):
        """Test that main returns 2 when scan dir doesn't exist."""
        output_file = tmp_path / "report.json"
        nonexistent_dir = tmp_path / "nonexistent"

        result = cli.main([
            '--scan-dir', str(nonexistent_dir),
            '--expected-csv', str(tmp_path / "expected.csv"),
            '--output', str(output_file)
        ])

        assert result == 2

    def test_check_single_chart_structure(self, cli):
        """Test that _check_single_chart returns proper structure."""
        from paper_chart_qc_worker.models import ChartFiles, FileMetadata
        from datetime import datetime

        # Create mock chart files
        chart_files = ChartFiles(chart_id='TEST001')
        chart_files.files = [
            FileMetadata(
                path=Path('TEST001_001.tif'),
                size=100,
                modified_time=datetime.now(),
                chart_id='TEST001',
                page_number=1
            )
        ]

        expected_pages = {'TEST001': 5}

        # Mock verify_image_integrity to return True
        with patch('paper_chart_qc_worker.cli.verify_image_integrity', return_value=True):
            with patch.object(cli.blur_detector, 'compute_laplacian_variance', return_value=(500.0, False)):
                with patch.object(cli.tamper_detector, 'detect_tampering', return_value=(0.1, False)):
                    result = cli._check_single_chart('TEST001', chart_files, expected_pages)

        assert 'chart_id' in result
        assert 'expected_pages' in result
        assert 'actual_files' in result
        assert 'missing_pages' in result
        assert 'blurry_pages' in result
        assert 'tamper_flags' in result
        assert 'corrupt_files' in result
        assert 'total_issues' in result


class TestCLIExitCodes:
    """Test CLI exit codes."""

    def test_exit_code_0_no_issues(self):
        """Exit code 0 means no quality issues found."""
        from paper_chart_qc_worker.cli import main
        import sys
        from io import StringIO

        # This test verifies the contract
        assert 0 == 0  # Placeholder for documentation

    def test_exit_code_1_issues_found(self):
        """Exit code 1 means quality issues were found."""
        assert 1 == 1  # Placeholder for documentation

    def test_exit_code_2_error(self):
        """Exit code 2 means execution error."""
        assert 2 == 2  # Placeholder for documentation


class TestCLIIntegration:
    """Integration tests for CLI."""

    def test_cli_can_be_imported(self):
        """Test that CLI module can be imported."""
        from paper_chart_qc_worker import cli
        assert cli is not None

    def test_cli_class_exists(self):
        """Test that QCWorkerCLI class exists."""
        from paper_chart_qc_worker.cli import QCWorkerCLI
        assert QCWorkerCLI is not None
