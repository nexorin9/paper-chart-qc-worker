"""Paper Chart QC Worker - A quality control tool for paper chart scanning."""

__version__ = "1.0.0"

from .cli import QCWorkerCLI
from .blur_detector import BlurDetector
from .tamper_detector import TamperDetector
from .data_scanner import scan_and_group, scan_directory
from .integrity_checker import verify_image_integrity
from .missing_page_detector import MissingPageDetector
from .auto_detect import AutoMissingPageDetector, auto_detect_missing_pages
from .report_generator import ReportGenerator
from .threshold_config import (
    BlurThreshold,
    EdgeThreshold,
    BrightnessThreshold,
    ThresholdConfig,
    ThresholdConfigManager,
    create_config_template,
    calibrate_blur_threshold,
    calibrate_edge_threshold,
    calibrate_brightness_threshold,
    run_calibration,
)
from .config_loader import load_expected_pages_from_csv, load_expected_pages_from_json, load_expected_pages_from_yaml
from .config_validation import (
    ConfigValidator,
    ValidationResult,
    ValidationError,
    validate_config,
    apply_default_values,
    get_config_error_message,
)
from .integration import (
    AnalysisConfig,
    ChartAnalysisResult,
    ScanAnalysisResult,
    scan_and_analyze,
    get_summary,
)
from .detect_report import (
    ChartDetectionResult,
    DetectionReportResult,
    detect_and_report,
    run_detect_and_report,
    to_report_format,
    generate_detection_report,
)

__all__ = [
    "QCWorkerCLI",
    "BlurDetector",
    "TamperDetector",
    "scan_and_group",
    "scan_directory",
    "verify_image_integrity",
    "MissingPageDetector",
    "AutoMissingPageDetector",
    "auto_detect_missing_pages",
    "ReportGenerator",
    "FileMetadata",
    "ChartFiles",
    "ScanResult",
    "MissingPageResult",
    "ChartQualityResult",
    "QualityIssue",
    # threshold config
    "BlurThreshold",
    "EdgeThreshold",
    "BrightnessThreshold",
    "ThresholdConfig",
    "ThresholdConfigManager",
    "create_config_template",
    "calibrate_blur_threshold",
    "calibrate_edge_threshold",
    "calibrate_brightness_threshold",
    "run_calibration",
    # config loader
    "load_expected_pages_from_csv",
    "load_expected_pages_from_json",
    "load_expected_pages_from_yaml",
    # config validation
    "ConfigValidator",
    "ValidationResult",
    "ValidationError",
    "validate_config",
    "apply_default_values",
    "get_config_error_message",
    # integration
    "AnalysisConfig",
    "ChartAnalysisResult",
    "ScanAnalysisResult",
    "scan_and_analyze",
    "get_summary",
    # detect_report
    "ChartDetectionResult",
    "DetectionReportResult",
    "detect_and_report",
    "run_detect_and_report",
    "to_report_format",
    "generate_detection_report",
]