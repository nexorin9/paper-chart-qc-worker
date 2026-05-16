"""Integration tests for the scan_and_analyze module."""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch
from dataclasses import dataclass

from paper_chart_qc_worker.integration import (
    AnalysisConfig,
    ScanAnalysisResult,
    ChartAnalysisResult,
    scan_and_analyze,
    _analyze_chart,
    get_summary
)
from paper_chart_qc_worker.models import (
    ScanResult, ChartFiles, FileMetadata, ChartQualityResult, QualityIssue
)
from paper_chart_qc_worker.blur_detector import BlurDetector
from paper_chart_qc_worker.tamper_detector import TamperDetector


# Sample test data
@pytest.fixture
def sample_scan_result() -> ScanResult:
    """Create a sample scan result for testing."""
    chart_a = ChartFiles(chart_id='CHART001')
    chart_a.files = [
        FileMetadata(path=Path('CHART001_001.tif'), size=1000, modified_time=None, chart_id='CHART001', page_number=1),
        FileMetadata(path=Path('CHART001_002.tif'), size=1000, modified_time=None, chart_id='CHART001', page_number=2),
        FileMetadata(path=Path('CHART001_003.tif'), size=1000, modified_time=None, chart_id='CHART001', page_number=3),
    ]

    chart_b = ChartFiles(chart_id='CHART002')
    chart_b.files = [
        FileMetadata(path=Path('CHART002_001.tif'), size=1000, modified_time=None, chart_id='CHART002', page_number=1),
        FileMetadata(path=Path('CHART002_002.tif'), size=1000, modified_time=None, chart_id='CHART002', page_number=2),
    ]

    return ScanResult(
        total_files=5,
        total_charts=2,
        charts={'CHART001': chart_a, 'CHART002': chart_b}
    )


class TestAnalysisConfig:
    """Tests for AnalysisConfig dataclass."""

    def test_default_values(self):
        """Test default configuration values."""
        config = AnalysisConfig()
        assert config.blur_threshold == 100.0
        assert config.edge_threshold == 0.15
        assert config.brightness_threshold == 0.30
        assert config.min_tamper_score == 0.25
        assert config.max_workers == 1
        assert config.skip_corrupted is True

    def test_custom_values(self):
        """Test custom configuration values."""
        config = AnalysisConfig(
            blur_threshold=150.0,
            edge_threshold=0.2,
            brightness_threshold=0.4,
            min_tamper_score=0.3,
            max_workers=4,
            skip_corrupted=False
        )
        assert config.blur_threshold == 150.0
        assert config.edge_threshold == 0.2
        assert config.brightness_threshold == 0.4
        assert config.min_tamper_score == 0.3
        assert config.max_workers == 4
        assert config.skip_corrupted is False


class TestScanAnalysisResult:
    """Tests for ScanAnalysisResult dataclass."""

    def test_empty_result(self, sample_scan_result):
        """Test creating an empty result."""
        result = ScanAnalysisResult(
            scan_result=sample_scan_result,
            chart_results={}
        )
        assert result.scan_result == sample_scan_result
        assert len(result.chart_results) == 0
        assert result.total_issues == 0


class TestChartAnalysisResult:
    """Tests for ChartAnalysisResult dataclass."""

    def test_chart_result_creation(self):
        """Test creating a chart analysis result."""
        quality = ChartQualityResult(chart_id='TEST001')
        result = ChartAnalysisResult(
            chart_id='TEST001',
            quality_result=quality,
            files_analyzed=3
        )
        assert result.chart_id == 'TEST001'
        assert result.files_analyzed == 3
        assert result.quality_result.chart_id == 'TEST001'


class TestGetSummary:
    """Tests for get_summary function."""

    def test_empty_summary(self, sample_scan_result):
        """Test summary with no chart results."""
        result = ScanAnalysisResult(
            scan_result=sample_scan_result,
            chart_results={}
        )
        summary = get_summary(result)
        assert summary['total_charts'] == 0
        assert summary['total_files_scanned'] == 5
        assert summary['total_blurry_pages'] == 0
        assert summary['total_tamper_flags'] == 0
        assert summary['total_corrupt_files'] == 0

    def test_summary_with_issues(self, sample_scan_result):
        """Test summary calculation with quality issues."""
        # Create a mock scan result
        scan_result = ScanResult(
            total_files=3,
            total_charts=1,
            charts={'CHART001': ChartFiles(chart_id='CHART001')}
        )

        # Create quality result with issues
        quality = ChartQualityResult(
            chart_id='CHART001',
            blurry_pages=[2, 5],
            tamper_flags=[3],
            corrupt_files=['file1.tif'],
            issues=[
                QualityIssue(path=Path('CHART001_002.tif'), issue_type='blur', severity='medium', value=50.0, message='Blur detected'),
                QualityIssue(path=Path('CHART001_005.tif'), issue_type='blur', severity='medium', value=60.0, message='Blur detected'),
                QualityIssue(path=Path('CHART001_003.tif'), issue_type='tamper', severity='high', value=0.3, message='Tampering detected'),
                QualityIssue(path=Path('file1.tif'), issue_type='corrupt', severity='high', message='File integrity check failed'),
            ]
        )

        chart_result = ChartAnalysisResult(
            chart_id='CHART001',
            quality_result=quality,
            files_analyzed=3
        )

        scan_analysis = ScanAnalysisResult(
            scan_result=scan_result,
            chart_results={'CHART001': chart_result},
            total_issues=4
        )

        summary = get_summary(scan_analysis)
        assert summary['total_charts'] == 1
        assert summary['total_files_scanned'] == 3
        assert summary['total_blurry_pages'] == 2
        assert summary['total_tamper_flags'] == 1
        assert summary['total_corrupt_files'] == 1
        assert summary['total_issues'] == 4
        assert summary['charts_with_issues'] == 1


class TestAnalyzeChart:
    """Tests for _analyze_chart function."""

    def test_analyze_chart_empty(self):
        """Test analyzing a chart with no files."""
        blur_detector = BlurDetector(threshold=100.0)
        tamper_detector = TamperDetector()
        config = AnalysisConfig()

        chart_files = ChartFiles(chart_id='EMPTY')
        result = _analyze_chart(
            chart_id='EMPTY',
            chart_files=chart_files,
            blur_detector=blur_detector,
            tamper_detector=tamper_detector,
            config=config
        )

        assert result.chart_id == 'EMPTY'
        assert result.files_analyzed == 0


class TestScanAndAnalyze:
    """Tests for scan_and_analyze function."""

    @patch('paper_chart_qc_worker.integration.scan_and_group')
    def test_scan_and_analyze_with_mock(self, mock_scan_and_group, tmp_path):
        """Test scan_and_analyze with mocked scan function."""
        # Create a mock scan result
        chart_files = ChartFiles(chart_id='MOCK001')
        mock_scan_and_group.return_value = ScanResult(
            total_files=0,
            total_charts=0,
            charts={'MOCK001': chart_files}
        )

        config = AnalysisConfig()
        result = scan_and_analyze(str(tmp_path), config)

        assert result.scan_result is not None
        assert isinstance(result, ScanAnalysisResult)

    @patch('paper_chart_qc_worker.integration.scan_and_group')
    def test_scan_and_analyze_progress_callback(self, mock_scan_and_group, tmp_path):
        """Test that progress callback is called."""
        mock_scan_and_group.return_value = ScanResult(
            total_files=0,
            total_charts=0,
            charts={}
        )

        callback = Mock()
        config = AnalysisConfig()

        scan_and_analyze(str(tmp_path), config, progress_callback=callback)

        # Should be called once for "Scanning" and once per chart
        assert callback.called

    def test_scan_and_analyze_with_custom_config(self, tmp_path):
        """Test scan_and_analyze with custom config."""
        config = AnalysisConfig(
            blur_threshold=200.0,
            edge_threshold=0.25,
            brightness_threshold=0.35,
            min_tamper_score=0.35
        )

        # With empty directory, should still return valid result structure
        with patch('paper_chart_qc_worker.integration.scan_and_group') as mock_scan:
            mock_scan.return_value = ScanResult(
                total_files=0,
                total_charts=0,
                charts={}
            )
            result = scan_and_analyze(str(tmp_path), config)

            assert isinstance(result, ScanAnalysisResult)
            assert result.total_issues == 0


class TestIntegrationWorkflow:
    """Integration tests for the complete workflow."""

    def test_config_defaults_match_spec(self):
        """Verify default config values match spec constants."""
        from paper_chart_qc_worker.integration import (
            DEFAULT_BLUR_THRESHOLD,
            DEFAULT_EDGE_THRESHOLD,
            DEFAULT_BRIGHTNESS_THRESHOLD,
            DEFAULT_MIN_TAMPER_SCORE
        )

        config = AnalysisConfig()
        assert config.blur_threshold == DEFAULT_BLUR_THRESHOLD
        assert config.edge_threshold == DEFAULT_EDGE_THRESHOLD
        assert config.brightness_threshold == DEFAULT_BRIGHTNESS_THRESHOLD
        assert config.min_tamper_score == DEFAULT_MIN_TAMPER_SCORE
