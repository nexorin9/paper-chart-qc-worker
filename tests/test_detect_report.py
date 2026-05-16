"""Integration tests for detect_and_report module."""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch

from paper_chart_qc_worker.detect_report import (
    ChartDetectionResult,
    DetectionReportResult,
    detect_and_report,
    run_detect_and_report,
    to_report_format,
    generate_detection_report,
)
from paper_chart_qc_worker.models import (
    ScanResult, ChartFiles, FileMetadata, ChartQualityResult, MissingPageResult
)
from paper_chart_qc_worker.integration import ChartAnalysisResult, ScanAnalysisResult


# Sample test data
@pytest.fixture
def sample_expected_config() -> dict:
    """Sample expected pages configuration."""
    return {
        'CHART001': 10,
        'CHART002': 8,
        'CHART003': 12,
    }


@pytest.fixture
def sample_files() -> list:
    """Sample file metadata list."""
    return [
        FileMetadata(path=Path('CHART001_001.tif'), size=1000, modified_time=None, chart_id='CHART001', page_number=1),
        FileMetadata(path=Path('CHART001_002.tif'), size=1000, modified_time=None, chart_id='CHART001', page_number=2),
        FileMetadata(path=Path('CHART001_003.tif'), size=1000, modified_time=None, chart_id='CHART001', page_number=3),
        FileMetadata(path=Path('CHART001_004.tif'), size=1000, modified_time=None, chart_id='CHART001', page_number=5),  # Page 4 missing
        FileMetadata(path=Path('CHART001_005.tif'), size=1000, modified_time=None, chart_id='CHART001', page_number=6),  # Page 4 and 7 missing
    ]


@pytest.fixture
def sample_scan_analysis_result() -> ScanAnalysisResult:
    """Sample scan analysis result with quality issues."""
    chart_files = ChartFiles(chart_id='CHART001')
    scan_result = ScanResult(
        total_files=5,
        total_charts=1,
        charts={'CHART001': chart_files}
    )

    quality = ChartQualityResult(
        chart_id='CHART001',
        blurry_pages=[2],
        tamper_flags=[3],
        corrupt_files=[]
    )

    chart_analysis = ChartAnalysisResult(
        chart_id='CHART001',
        quality_result=quality,
        files_analyzed=5
    )

    return ScanAnalysisResult(
        scan_result=scan_result,
        chart_results={'CHART001': chart_analysis}
    )


class TestChartDetectionResult:
    """Tests for ChartDetectionResult dataclass."""

    def test_total_issues_empty(self):
        """Test total_issues with no issues."""
        result = ChartDetectionResult(
            chart_id='TEST001',
            expected_pages=10,
            actual_files=10
        )
        assert result.total_issues == 0

    def test_total_issues_with_missing(self):
        """Test total_issues with missing pages."""
        result = ChartDetectionResult(
            chart_id='TEST001',
            expected_pages=10,
            actual_files=8,
            missing_pages=[9, 10]
        )
        assert result.total_issues == 2

    def test_total_issues_with_multiple(self):
        """Test total_issues with multiple issue types."""
        result = ChartDetectionResult(
            chart_id='TEST001',
            expected_pages=10,
            actual_files=7,
            missing_pages=[8, 9, 10],
            blurry_pages=[2],
            tamper_flags=[3],
            corrupt_files=['file1.tif', 'file2.tif']
        )
        assert result.total_issues == 7


class TestDetectionReportResult:
    """Tests for DetectionReportResult dataclass."""

    def test_empty_result(self):
        """Test empty detection report result."""
        result = DetectionReportResult(
            chart_results={},
            total_charts=0,
            total_files=0,
            total_missing=0,
            total_blurry=0,
            total_tamper=0,
            total_corrupt=0,
            charts_with_issues=0
        )
        assert result.total_charts == 0


class TestDetectAndReport:
    """Tests for detect_and_report function."""

    def test_detect_and_report_missing_pages(self, sample_files, sample_expected_config):
        """Test detecting missing pages."""
        result = detect_and_report(
            chart_id='CHART001',
            files=sample_files,
            expected_config=sample_expected_config
        )

        assert result.chart_id == 'CHART001'
        assert result.expected_pages == 10
        assert result.actual_files == 5
        # Pages 4 and 7 should be missing
        assert 4 in result.missing_pages
        assert 7 in result.missing_pages

    def test_detect_and_report_with_quality(
        self, sample_files, sample_expected_config, sample_scan_analysis_result
    ):
        """Test detecting with quality analysis results."""
        # Get the chart analysis result
        chart_analysis = sample_scan_analysis_result.chart_results['CHART001']

        result = detect_and_report(
            chart_id='CHART001',
            files=sample_files,
            expected_config=sample_expected_config,
            scan_analysis=chart_analysis
        )

        assert result.chart_id == 'CHART001'
        assert len(result.blurry_pages) == 1
        assert len(result.tamper_flags) == 1


class TestRunDetectAndReport:
    """Tests for run_detect_and_report function."""

    def test_run_detect_and_report_empty(self, sample_expected_config):
        """Test with empty scan result."""
        scan_result = ScanResult(total_files=0, total_charts=0, charts={})
        scan_analysis = ScanAnalysisResult(
            scan_result=scan_result,
            chart_results={}
        )

        result = run_detect_and_report(scan_analysis, sample_expected_config)

        assert result.total_charts == 0
        assert result.total_files == 0

    def test_run_detect_and_report_single_chart(
        self, sample_scan_analysis_result, sample_expected_config
    ):
        """Test with single chart."""
        result = run_detect_and_report(
            sample_scan_analysis_result,
            sample_expected_config
        )

        assert result.total_charts == 1
        assert result.charts_with_issues == 1


class TestToReportFormat:
    """Tests for to_report_format function."""

    def test_to_report_format_empty(self):
        """Test converting empty result to report format."""
        detection_result = DetectionReportResult(
            chart_results={},
            total_charts=0,
            total_files=0,
            total_missing=0,
            total_blurry=0,
            total_tamper=0,
            total_corrupt=0,
            charts_with_issues=0
        )

        report = to_report_format(detection_result)

        assert 'charts' in report
        assert 'summary' in report
        assert len(report['charts']) == 0

    def test_to_report_format_with_data(self):
        """Test converting result with data to report format."""
        chart_result = ChartDetectionResult(
            chart_id='CHART001',
            expected_pages=10,
            actual_files=8,
            missing_pages=[9, 10]
        )

        detection_result = DetectionReportResult(
            chart_results={'CHART001': chart_result},
            total_charts=1,
            total_files=8,
            total_missing=2,
            total_blurry=0,
            total_tamper=0,
            total_corrupt=0,
            charts_with_issues=1
        )

        report = to_report_format(detection_result)

        assert len(report['charts']) == 1
        assert report['charts'][0]['chart_id'] == 'CHART001'
        assert report['charts'][0]['missing_pages'] == [9, 10]
        assert report['summary']['total_missing_pages'] == 2


class TestGenerateDetectionReport:
    """Tests for generate_detection_report function."""

    def test_generate_json_report(self, tmp_path, sample_expected_config):
        """Test generating JSON report."""
        # Create a simple detection result
        chart_result = ChartDetectionResult(
            chart_id='TEST001',
            expected_pages=10,
            actual_files=10
        )

        detection_result = DetectionReportResult(
            chart_results={'TEST001': chart_result},
            total_charts=1,
            total_files=10,
            total_missing=0,
            total_blurry=0,
            total_tamper=0,
            total_corrupt=0,
            charts_with_issues=0
        )

        output_path = tmp_path / "report.json"

        # This should not raise
        generate_detection_report(detection_result, output_path, format='json')

        assert output_path.exists()

    def test_generate_csv_report(self, tmp_path, sample_expected_config):
        """Test generating CSV report."""
        chart_result = ChartDetectionResult(
            chart_id='TEST001',
            expected_pages=10,
            actual_files=10
        )

        detection_result = DetectionReportResult(
            chart_results={'TEST001': chart_result},
            total_charts=1,
            total_files=10,
            total_missing=0,
            total_blurry=0,
            total_tamper=0,
            total_corrupt=0,
            charts_with_issues=0
        )

        output_path = tmp_path / "report.csv"

        generate_detection_report(detection_result, output_path, format='csv')

        assert output_path.exists()

    def test_generate_report_invalid_format(self, tmp_path):
        """Test that invalid format raises ValueError."""
        detection_result = DetectionReportResult(
            chart_results={},
            total_charts=0,
            total_files=0,
            total_missing=0,
            total_blurry=0,
            total_tamper=0,
            total_corrupt=0,
            charts_with_issues=0
        )

        output_path = tmp_path / "report.txt"

        with pytest.raises(ValueError, match="Unknown format"):
            generate_detection_report(detection_result, output_path, format='invalid')
