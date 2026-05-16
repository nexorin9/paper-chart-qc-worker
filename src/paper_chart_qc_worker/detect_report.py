"""Detection and reporting integration module.

Combines missing page detection with report generation to produce
complete quality control results.
"""

import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field

from .missing_page_detector import MissingPageDetector
from .report_generator import ReportGenerator
from .models import FileMetadata
from .integration import ScanAnalysisResult, ChartAnalysisResult

logger = logging.getLogger(__name__)


@dataclass
class ChartDetectionResult:
    """Complete detection result for a single chart."""
    chart_id: str
    expected_pages: int
    actual_files: int
    missing_pages: List[int] = field(default_factory=list)
    blurry_pages: List[int] = field(default_factory=list)
    tamper_flags: List[int] = field(default_factory=list)
    corrupt_files: List[str] = field(default_factory=list)
    quality_issues: List[str] = field(default_factory=list)

    @property
    def total_issues(self) -> int:
        """Total count of all issues."""
        return (len(self.missing_pages) +
                len(self.blurry_pages) +
                len(self.tamper_flags) +
                len(self.corrupt_files))


@dataclass
class DetectionReportResult:
    """Complete result for detect and report workflow."""
    chart_results: Dict[str, ChartDetectionResult]
    total_charts: int
    total_files: int
    total_missing: int
    total_blurry: int
    total_tamper: int
    total_corrupt: int
    charts_with_issues: int
    errors: List[str] = field(default_factory=list)


def detect_and_report(
    chart_id: str,
    files: List[FileMetadata],
    expected_config: Dict[str, int],
    scan_analysis: Optional[ChartAnalysisResult] = None
) -> ChartDetectionResult:
    """
    Detect missing pages and combine with quality analysis results.

    Args:
        chart_id: The chart ID to check
        files: List of file metadata for this chart
        expected_config: Dict mapping chart_id to expected page count
        scan_analysis: Optional quality analysis results from image scanning

    Returns:
        ChartDetectionResult with combined detection results
    """
    result = ChartDetectionResult(
        chart_id=chart_id,
        expected_pages=expected_config.get(chart_id, len(files)),
        actual_files=len(files)
    )

    # Get missing page detection
    detector = MissingPageDetector(expected_pages_config=expected_config)

    try:
        missing_result = detector.detect_missing_by_count(
            chart_id=chart_id,
            expected_count=expected_config.get(chart_id, len(files)),
            actual_files=files
        )
        result.missing_pages = missing_result.missing_pages
    except Exception as e:
        logger.warning(f"Error detecting missing pages for {chart_id}: {e}")
        result.quality_issues.append(f"Missing page detection error: {e}")

    # Add quality analysis results if available
    if scan_analysis is not None:
        result.blurry_pages = _get_page_numbers(
            scan_analysis.quality_result.blurry_pages
        )
        result.tamper_flags = _get_page_numbers(
            scan_analysis.quality_result.tamper_flags
        )
        result.corrupt_files = [
            str(f) for f in scan_analysis.quality_result.corrupt_files
        ]

    return result


def _get_page_numbers(page_list: List[int]) -> List[int]:
    """Ensure page numbers are integers."""
    return [int(p) for p in page_list]


def run_detect_and_report(
    scan_analysis_result: ScanAnalysisResult,
    expected_config: Dict[str, int]
) -> DetectionReportResult:
    """
    Run detection and reporting for all scanned charts.

    Args:
        scan_analysis_result: Results from scan_and_analyze
        expected_config: Dict mapping chart_id to expected page count

    Returns:
        DetectionReportResult with complete results
    """
    chart_results: Dict[str, ChartDetectionResult] = {}
    errors: List[str] = []

    total_missing = 0
    total_blurry = 0
    total_tamper = 0
    total_corrupt = 0
    charts_with_issues = 0

    for chart_id, chart_files in scan_analysis_result.scan_result.charts.items():
        try:
            # Get quality analysis if available
            scan_analysis = scan_analysis_result.chart_results.get(chart_id)

            detection_result = detect_and_report(
                chart_id=chart_id,
                files=chart_files.files,
                expected_config=expected_config,
                scan_analysis=scan_analysis
            )
            chart_results[chart_id] = detection_result

            # Accumulate totals
            total_missing += len(detection_result.missing_pages)
            total_blurry += len(detection_result.blurry_pages)
            total_tamper += len(detection_result.tamper_flags)
            total_corrupt += len(detection_result.corrupt_files)

            if detection_result.total_issues > 0:
                charts_with_issues += 1

        except Exception as e:
            logger.error(f"Error processing chart {chart_id}: {e}")
            errors.append(f"Error processing {chart_id}: {e}")

    return DetectionReportResult(
        chart_results=chart_results,
        total_charts=len(chart_results),
        total_files=scan_analysis_result.scan_result.total_files,
        total_missing=total_missing,
        total_blurry=total_blurry,
        total_tamper=total_tamper,
        total_corrupt=total_corrupt,
        charts_with_issues=charts_with_issues,
        errors=errors
    )


def to_report_format(detection_result: DetectionReportResult) -> Dict[str, Any]:
    """
    Convert DetectionReportResult to format expected by ReportGenerator.

    Args:
        detection_result: Result from run_detect_and_report

    Returns:
        Dict with 'charts' list and 'summary' suitable for report generation
    """
    charts = []

    for chart_id, result in detection_result.chart_results.items():
        chart_dict = {
            'chart_id': chart_id,
            'expected_pages': result.expected_pages,
            'actual_files': result.actual_files,
            'missing_pages': result.missing_pages,
            'blurry_pages': result.blurry_pages,
            'tamper_flags': result.tamper_flags,
            'corrupt_files': result.corrupt_files,
            'total_issues': result.total_issues,
        }
        charts.append(chart_dict)

    return {
        'total_charts': detection_result.total_charts,
        'total_files': detection_result.total_files,
        'charts': charts,
        'summary': {
            'total_missing_pages': detection_result.total_missing,
            'total_blurry_pages': detection_result.total_blurry,
            'total_tamper_flags': detection_result.total_tamper,
            'total_corrupt_files': detection_result.total_corrupt,
            'charts_with_issues': detection_result.charts_with_issues,
        },
        'errors': detection_result.errors
    }


def generate_detection_report(
    detection_result: DetectionReportResult,
    output_path: Path,
    format: str = 'json'
) -> None:
    """
    Generate a complete detection report.

    Args:
        detection_result: Result from run_detect_and_report
        output_path: Path to write the report
        format: 'json' or 'csv'
    """
    report_gen = ReportGenerator()

    if format == 'json':
        report_gen.generate_json_report(
            to_report_format(detection_result),
            output_path
        )
    elif format == 'csv':
        report_gen.generate_csv_summary(
            to_report_format(detection_result),
            output_path
        )
    else:
        raise ValueError(f"Unknown format: {format}. Use 'json' or 'csv'")
