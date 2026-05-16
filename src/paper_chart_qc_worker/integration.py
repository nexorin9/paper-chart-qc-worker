"""Integration module - combines data scanning with image quality analysis."""

import logging
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from typing import Optional, Callable, List, Dict, Any
from dataclasses import dataclass, field

from .data_scanner import scan_and_group, sort_files_by_page
from .blur_detector import BlurDetector
from .tamper_detector import TamperDetector
from .integrity_checker import verify_images_batch, get_valid_files, get_corrupted_files
from .models import (
    ChartFiles, ScanResult,
    ChartQualityResult, QualityIssue
)

logger = logging.getLogger(__name__)


# Default thresholds
DEFAULT_BLUR_THRESHOLD = 100.0
DEFAULT_EDGE_THRESHOLD = 0.15
DEFAULT_BRIGHTNESS_THRESHOLD = 0.30
DEFAULT_MIN_TAMPER_SCORE = 0.25


@dataclass
class AnalysisConfig:
    """Configuration for the scan and analyze workflow."""
    blur_threshold: float = DEFAULT_BLUR_THRESHOLD
    edge_threshold: float = DEFAULT_EDGE_THRESHOLD
    brightness_threshold: float = DEFAULT_BRIGHTNESS_THRESHOLD
    min_tamper_score: float = DEFAULT_MIN_TAMPER_SCORE
    max_workers: int = 1  # Number of parallel workers (0 = auto, use all CPU cores)
    skip_corrupted: bool = True  # Skip corrupted files in analysis


@dataclass
class ChartAnalysisResult:
    """Result of analyzing a single chart."""
    chart_id: str
    quality_result: ChartQualityResult
    files_analyzed: int = 0
    errors: List[str] = field(default_factory=list)


@dataclass
class ScanAnalysisResult:
    """Result of the complete scan and analyze workflow."""
    scan_result: ScanResult
    chart_results: Dict[str, ChartAnalysisResult]
    total_issues: int = 0
    analysis_errors: List[str] = field(default_factory=list)


def scan_and_analyze(
    scan_dir: str,
    config: Optional[AnalysisConfig] = None,
    progress_callback: Optional[Callable[[str, int, int], None]] = None
) -> ScanAnalysisResult:
    """
    Main function that scans a directory and analyzes chart quality.

    Args:
        scan_dir: Directory path to scan for chart images
        config: Analysis configuration with thresholds
        progress_callback: Optional callback(chart_id, current, total) for progress updates

    Returns:
        ScanAnalysisResult containing scan and quality analysis results
    """
    if config is None:
        config = AnalysisConfig()

    # Scan directory and group files
    if progress_callback:
        progress_callback("Scanning", 0, 0)

    scan_result = scan_and_group(scan_dir, recursive=True, include_archives=True)

    chart_results: Dict[str, ChartAnalysisResult] = {}
    total_issues = 0
    analysis_errors: List[str] = []

    # Determine number of workers
    num_workers = config.max_workers if config.max_workers > 0 else os.cpu_count() or 1

    # Prepare config dict for worker processes
    config_dict = {
        'blur_threshold': config.blur_threshold,
        'edge_threshold': config.edge_threshold,
        'brightness_threshold': config.brightness_threshold,
        'min_tamper_score': config.min_tamper_score,
        'skip_corrupted': config.skip_corrupted,
    }

    # Process each chart
    chart_ids = list(scan_result.charts.keys())
    total_charts = len(chart_ids)

    if num_workers > 1 and total_charts > 1:
        # Parallel processing
        work_items = []
        for chart_id in chart_ids:
            chart_files = scan_result.charts[chart_id]
            sorted_files = sort_files_by_page(chart_files.files)
            file_paths = [f.path for f in sorted_files]
            work_items.append((chart_id, file_paths, config_dict))

        with ProcessPoolExecutor(max_workers=num_workers) as executor:
            futures = {executor.submit(_analyze_chart_worker, item): item[0] for item in work_items}

            for idx, future in enumerate(as_completed(futures)):
                chart_id = futures[future]
                try:
                    result = future.result()
                    chart_results[chart_id] = result
                    total_issues += result.quality_result.total_issues
                    analysis_errors.extend(result.errors)
                except Exception as e:
                    logger.error(f"Error processing chart {chart_id}: {e}")
                    analysis_errors.append(f"Error processing {chart_id}: {e}")

                if progress_callback:
                    progress_callback(chart_id, idx + 1, total_charts)
    else:
        # Sequential processing (single worker)
        blur_detector = BlurDetector(threshold=config.blur_threshold)
        tamper_detector = TamperDetector(
            edge_threshold=config.edge_threshold,
            brightness_threshold=config.brightness_threshold,
            min_tamper_score=config.min_tamper_score
        )

        for idx, chart_id in enumerate(chart_ids):
            chart_files = scan_result.charts[chart_id]
            result = _analyze_chart(
                chart_id=chart_id,
                chart_files=chart_files,
                blur_detector=blur_detector,
                tamper_detector=tamper_detector,
                config=config
            )
            chart_results[chart_id] = result
            total_issues += result.quality_result.total_issues
            analysis_errors.extend(result.errors)

            if progress_callback:
                progress_callback(chart_id, idx + 1, total_charts)

    return ScanAnalysisResult(
        scan_result=scan_result,
        chart_results=chart_results,
        total_issues=total_issues,
        analysis_errors=analysis_errors
    )


def _analyze_chart(
    chart_id: str,
    chart_files: ChartFiles,
    blur_detector: BlurDetector,
    tamper_detector: TamperDetector,
    config: AnalysisConfig
) -> ChartAnalysisResult:
    """
    Analyze a single chart's files for quality issues.

    Args:
        chart_id: The chart identifier
        chart_files: Collection of files for this chart
        blur_detector: Blur detector instance
        tamper_detector: Tamper detector instance
        config: Analysis configuration

    Returns:
        ChartAnalysisResult with quality analysis
    """
    quality_result = ChartQualityResult(chart_id=chart_id)
    errors: List[str] = []
    files_analyzed = 0

    try:
        # Sort files by page number
        sorted_files = sort_files_by_page(chart_files.files)

        # First, verify integrity of all files
        file_paths = [f.path for f in sorted_files]
        integrity_results = verify_images_batch(file_paths)

        # Get valid files (skip corrupted if configured)
        if config.skip_corrupted:
            valid_paths = get_valid_files(integrity_results)
            corrupted_paths = get_corrupted_files(integrity_results)

            # Record corrupted files as issues
            for path in corrupted_paths:
                quality_result.corrupt_files.append(str(path))
                quality_result.issues.append(QualityIssue(
                    path=path,
                    issue_type='corrupt',
                    severity='high',
                    message='File integrity check failed'
                ))
        else:
            valid_paths = file_paths

        # Analyze each valid file
        for path in valid_paths:
            try:
                # Blur detection
                _, is_blurry = blur_detector.compute_laplacian_variance(path)
                if is_blurry:
                    page_num = blur_detector._extract_page_number(path)
                    if page_num is None:
                        page_num = len(quality_result.blurry_pages) + 1
                    quality_result.blurry_pages.append(page_num)
                    quality_result.issues.append(QualityIssue(
                        path=path,
                        issue_type='blur',
                        severity='medium',
                        message=f'Blur detected (threshold={blur_detector.threshold})'
                    ))

                # Tamper detection
                _, is_tampered = tamper_detector.detect_tampering(path)
                if is_tampered:
                    page_num = tamper_detector._extract_page_number(path)
                    if page_num is None:
                        page_num = len(quality_result.tamper_flags) + 1
                    quality_result.tamper_flags.append(page_num)
                    quality_result.issues.append(QualityIssue(
                        path=path,
                        issue_type='tamper',
                        severity='high',
                        message='Tampering indicators detected'
                    ))

                files_analyzed += 1

            except Exception as e:
                logger.warning(f"Error analyzing file {path}: {e}")
                errors.append(f"Error analyzing {path}: {e}")

    except Exception as e:
        logger.error(f"Error analyzing chart {chart_id}: {e}")
        errors.append(f"Error analyzing chart {chart_id}: {e}")
        quality_result.corrupt_files.append(f"Chart-level error: {e}")

    return ChartAnalysisResult(
        chart_id=chart_id,
        quality_result=quality_result,
        files_analyzed=files_analyzed,
        errors=errors
    )


def _analyze_chart_worker(args: tuple) -> ChartAnalysisResult:
    """
    Worker function for parallel chart analysis.
    Must be a top-level function for ProcessPoolExecutor to pickle it.

    Args:
        args: Tuple of (chart_id, file_paths, config_dict)

    Returns:
        ChartAnalysisResult with quality analysis
    """
    chart_id, file_paths, config_dict = args

    # Re-create detectors in worker process
    blur_detector = BlurDetector(threshold=config_dict['blur_threshold'])
    tamper_detector = TamperDetector(
        edge_threshold=config_dict['edge_threshold'],
        brightness_threshold=config_dict['brightness_threshold'],
        min_tamper_score=config_dict['min_tamper_score']
    )

    quality_result = ChartQualityResult(chart_id=chart_id)
    errors: List[str] = []
    files_analyzed = 0

    try:
        # Verify integrity of all files
        integrity_results = verify_images_batch(file_paths)

        if config_dict['skip_corrupted']:
            valid_paths = get_valid_files(integrity_results)
            corrupted_paths = get_corrupted_files(integrity_results)

            for path in corrupted_paths:
                quality_result.corrupt_files.append(str(path))
                quality_result.issues.append(QualityIssue(
                    path=path,
                    issue_type='corrupt',
                    severity='high',
                    message='File integrity check failed'
                ))
        else:
            valid_paths = file_paths

        # Sort valid paths by filename
        valid_paths = sorted(valid_paths, key=lambda p: str(p))

        # Analyze each valid file
        for path in valid_paths:
            try:
                _, is_blurry = blur_detector.compute_laplacian_variance(path)
                if is_blurry:
                    page_num = blur_detector._extract_page_number(path)
                    if page_num is None:
                        page_num = len(quality_result.blurry_pages) + 1
                    quality_result.blurry_pages.append(page_num)
                    quality_result.issues.append(QualityIssue(
                        path=str(path),
                        issue_type='blur',
                        severity='medium',
                        message=f'Blur detected (threshold={blur_detector.threshold})'
                    ))

                _, is_tampered = tamper_detector.detect_tampering(path)
                if is_tampered:
                    page_num = tamper_detector._extract_page_number(path)
                    if page_num is None:
                        page_num = len(quality_result.tamper_flags) + 1
                    quality_result.tamper_flags.append(page_num)
                    quality_result.issues.append(QualityIssue(
                        path=str(path),
                        issue_type='tamper',
                        severity='high',
                        message='Tampering indicators detected'
                    ))

                files_analyzed += 1

            except Exception as e:
                logger.warning(f"Error analyzing file {path}: {e}")
                errors.append(f"Error analyzing {path}: {e}")

    except Exception as e:
        logger.error(f"Error analyzing chart {chart_id}: {e}")
        errors.append(f"Error analyzing chart {chart_id}: {e}")

    return ChartAnalysisResult(
        chart_id=chart_id,
        quality_result=quality_result,
        files_analyzed=files_analyzed,
        errors=errors
    )


def get_summary(scan_analysis_result: ScanAnalysisResult) -> Dict[str, Any]:
    """
    Generate a summary dict from scan analysis result.

    Args:
        scan_analysis_result: Result from scan_and_analyze

    Returns:
        Summary dict with totals and statistics
    """
    total_charts = len(scan_analysis_result.chart_results)
    total_blurry = 0
    total_tamper = 0
    total_corrupt = 0

    for result in scan_analysis_result.chart_results.values():
        total_blurry += len(result.quality_result.blurry_pages)
        total_tamper += len(result.quality_result.tamper_flags)
        total_corrupt += len(result.quality_result.corrupt_files)

    return {
        'total_charts': total_charts,
        'total_files_scanned': scan_analysis_result.scan_result.total_files,
        'total_blurry_pages': total_blurry,
        'total_tamper_flags': total_tamper,
        'total_corrupt_files': total_corrupt,
        'total_issues': scan_analysis_result.total_issues,
        'charts_with_issues': sum(
            1 for r in scan_analysis_result.chart_results.values()
            if r.quality_result.total_issues > 0
        )
    }
