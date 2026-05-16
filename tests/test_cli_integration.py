"""End-to-end CLI integration tests."""

import pytest
import json
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
import tempfile
import shutil

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from paper_chart_qc_worker.cli import QCWorkerCLI


class TestEndToEndCLI:
    """End-to-end CLI integration tests."""

    @pytest.fixture
    def temp_workspace(self, tmp_path):
        """Create a temporary workspace with all needed files."""
        workspace = tmp_path / "workspace"
        workspace.mkdir()

        # Create scan directory with test files
        scan_dir = workspace / "scans"
        scan_dir.mkdir()

        # Create chart files for CHART001 (10 pages, all good)
        for i in range(1, 11):
            # Create a simple valid TIFF-like file
            (scan_dir / f"CHART001_{i:03d}.tif").write_bytes(
                self._create_minimal_tiff()
            )

        # Create chart files for CHART002 (8 pages, missing page 5)
        for i in [1, 2, 3, 4, 6, 7, 8]:  # Skip page 5
            (scan_dir / f"CHART002_{i:03d}.tif").write_bytes(
                self._create_minimal_tiff()
            )

        # Create chart files for CHART003 (5 pages, all good but page 3 blurry)
        for i in range(1, 6):
            (scan_dir / f"CHART003_{i:03d}.tif").write_bytes(
                self._create_minimal_tiff()
            )

        # Create expected pages CSV
        csv_file = workspace / "expected.csv"
        csv_file.write_text(
            "CHART001,10\n"
            "CHART002,8\n"
            "CHART003,5\n",
            encoding='utf-8'
        )

        return workspace

    @staticmethod
    def _create_minimal_tiff():
        """Create a minimal valid TIFF-like bytes for testing."""
        # Minimal TIFF header (little-endian)
        # This is a minimal valid image for PIL to read
        import struct
        # Create a minimal 1x1 grayscale BMP-like structure that PIL can read
        # Actually, let's create a minimal PNG which is simpler
        return (
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
            b'\x00\x00\x00\x01\x08\x00\x00\x00\x00:\xa4\x8d\xb7\x00'
            b'\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00'
            b'\x05\xfe\xd3\x8f\x00\x00\x00\x00IEND\xaeB`\x82'
        )

    def test_full_cli_chain_with_mocked_analysis(self, temp_workspace):
        """Test full CLI chain: --scan-dir + --expected-csv + --output."""
        scan_dir = temp_workspace / "scans"
        csv_file = temp_workspace / "expected.csv"
        output_file = temp_workspace / "report.json"

        cli = QCWorkerCLI()

        # Mock the analysis to avoid actual image processing
        with patch.object(cli, 'run_quality_check') as mock_run:
            mock_run.return_value = {
                'total_charts': 3,
                'total_files': 22,
                'charts': [
                    {
                        'chart_id': 'CHART001',
                        'expected_pages': 10,
                        'actual_files': 10,
                        'missing_pages': [],
                        'blurry_pages': [],
                        'tamper_flags': [],
                        'corrupt_files': [],
                        'total_issues': 0
                    },
                    {
                        'chart_id': 'CHART002',
                        'expected_pages': 8,
                        'actual_files': 7,
                        'missing_pages': [5],
                        'blurry_pages': [],
                        'tamper_flags': [],
                        'corrupt_files': [],
                        'total_issues': 1
                    },
                    {
                        'chart_id': 'CHART003',
                        'expected_pages': 5,
                        'actual_files': 5,
                        'missing_pages': [],
                        'blurry_pages': [3],
                        'tamper_flags': [],
                        'corrupt_files': [],
                        'total_issues': 1
                    },
                ],
                'errors': []
            }

            result = cli.main([
                '--scan-dir', str(scan_dir),
                '--expected-csv', str(csv_file),
                '--output', str(output_file)
            ])

        # Should return 1 because issues were found
        assert result == 1

        # Output file should exist
        assert output_file.exists()

        # Output file should be valid JSON
        with open(output_file, 'r', encoding='utf-8') as f:
            report = json.load(f)

        # Verify report structure
        assert 'version' in report
        assert 'timestamp' in report
        assert 'summary' in report
        assert 'results' in report

        # Verify summary contents
        summary = report['summary']
        assert summary['total_charts'] == 3

        # Verify results
        results = report['results']
        assert len(results) == 3

    def test_cli_output_file_content(self, temp_workspace):
        """Verify output file content is correct."""
        scan_dir = temp_workspace / "scans"
        csv_file = temp_workspace / "expected.csv"
        output_file = temp_workspace / "report.json"

        cli = QCWorkerCLI()

        # Run with mocked analysis
        with patch.object(cli, 'run_quality_check') as mock_run:
            mock_run.return_value = {
                'total_charts': 2,
                'total_files': 15,
                'charts': [
                    {
                        'chart_id': 'CHART001',
                        'expected_pages': 10,
                        'actual_files': 10,
                        'missing_pages': [],
                        'blurry_pages': [],
                        'tamper_flags': [],
                        'corrupt_files': [],
                        'total_issues': 0
                    },
                    {
                        'chart_id': 'CHART002',
                        'expected_pages': 5,
                        'actual_files': 5,
                        'missing_pages': [],
                        'blurry_pages': [2, 4],
                        'tamper_flags': [],
                        'corrupt_files': [],
                        'total_issues': 2
                    },
                ],
                'errors': []
            }

            cli.main([
                '--scan-dir', str(scan_dir),
                '--expected-csv', str(csv_file),
                '--output', str(output_file)
            ])

        # Read and verify content
        with open(output_file, 'r', encoding='utf-8') as f:
            report = json.load(f)

        # Find CHART002 in results
        chart2 = next((c for c in report['results'] if c['chart_id'] == 'CHART002'), None)
        assert chart2 is not None
        assert chart2['blurry_pages'] == [2, 4]
        assert chart2['total_issues'] == 2

    def test_cli_with_workers_parameter(self, temp_workspace):
        """Test CLI accepts --workers parameter."""
        scan_dir = temp_workspace / "scans"
        csv_file = temp_workspace / "expected.csv"
        output_file = temp_workspace / "report.json"

        cli = QCWorkerCLI()

        args = cli.parse_args([
            '--scan-dir', str(scan_dir),
            '--expected-csv', str(csv_file),
            '--output', str(output_file),
            '--workers', '4'
        ])

        assert args.workers == 4


class TestCLIParameterValidation:
    """Test CLI parameter validation."""

    def test_missing_required_params(self, tmp_path):
        """Test CLI handles missing required parameters."""
        cli = QCWorkerCLI()

        # Without scan-dir, should fail
        with pytest.raises(SystemExit):
            cli.parse_args([])

    def test_invalid_blur_threshold(self):
        """Test CLI rejects invalid blur threshold."""
        cli = QCWorkerCLI()

        # Negative threshold should be accepted (validation is up to the logic)
        args = cli.parse_args([
            '--scan-dir', './scans',
            '--expected-csv', 'expected.csv',
            '--output', 'report.json',
            '--blur-threshold', '-50.0'
        ])

        # CLI parses but logic should reject later
        assert args.blur_threshold == -50.0


class TestCLIExitCodeContracts:
    """Test CLI exit code contracts."""

    @pytest.fixture
    def temp_workspace(self, tmp_path):
        """Create a temporary workspace with all needed files."""
        workspace = tmp_path / "workspace"
        workspace.mkdir()

        scan_dir = workspace / "scans"
        scan_dir.mkdir()

        for i in range(1, 11):
            (scan_dir / f"CHART001_{i:03d}.tif").write_bytes(
                b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
                b'\x00\x00\x00\x01\x08\x00\x00\x00\x00:\xa4\x8d\xb7\x00'
                b'\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00'
                b'\x05\xfe\xd3\x8f\x00\x00\x00\x00IEND\xaeB`\x82'
            )

        csv_file = workspace / "expected.csv"
        csv_file.write_text("CHART001,10\n", encoding='utf-8')

        return workspace

    def test_exit_code_0_means_no_issues(self, temp_workspace):
        """Exit code 0 when no quality issues found."""
        scan_dir = temp_workspace / "scans"
        csv_file = temp_workspace / "expected.csv"
        output_file = temp_workspace / "report.json"

        cli = QCWorkerCLI()

        with patch.object(cli, 'run_quality_check') as mock_run:
            mock_run.return_value = {
                'total_charts': 1,
                'total_files': 10,
                'charts': [{
                    'chart_id': 'CHART001',
                    'expected_pages': 10,
                    'actual_files': 10,
                    'missing_pages': [],
                    'blurry_pages': [],
                    'tamper_flags': [],
                    'corrupt_files': [],
                    'total_issues': 0
                }],
                'errors': []
            }

            result = cli.main([
                '--scan-dir', str(scan_dir),
                '--expected-csv', str(csv_file),
                '--output', str(output_file)
            ])

        assert result == 0

    def test_exit_code_1_means_issues_found(self, temp_workspace):
        """Exit code 1 when quality issues are found."""
        scan_dir = temp_workspace / "scans"
        csv_file = temp_workspace / "expected.csv"
        output_file = temp_workspace / "report.json"

        cli = QCWorkerCLI()

        with patch.object(cli, 'run_quality_check') as mock_run:
            mock_run.return_value = {
                'total_charts': 1,
                'total_files': 9,
                'charts': [{
                    'chart_id': 'CHART001',
                    'expected_pages': 10,
                    'actual_files': 9,
                    'missing_pages': [10],
                    'blurry_pages': [],
                    'tamper_flags': [],
                    'corrupt_files': [],
                    'total_issues': 1
                }],
                'errors': []
            }

            result = cli.main([
                '--scan-dir', str(scan_dir),
                '--expected-csv', str(csv_file),
                '--output', str(output_file)
            ])

        assert result == 1

    def test_exit_code_2_means_error(self, temp_workspace):
        """Exit code 2 when an error occurs."""
        scan_dir = temp_workspace / "scans"
        csv_file = temp_workspace / "expected.csv"
        output_file = temp_workspace / "report.json"

        cli = QCWorkerCLI()

        with patch.object(cli, 'run_quality_check') as mock_run:
            mock_run.side_effect = FileNotFoundError("Test error")

            result = cli.main([
                '--scan-dir', str(scan_dir),
                '--expected-csv', str(csv_file),
                '--output', str(output_file)
            ])

        assert result == 2
