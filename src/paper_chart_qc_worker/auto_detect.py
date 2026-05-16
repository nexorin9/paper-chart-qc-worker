"""Automatic missing page detection with OCR fallback.

This module provides automatic detection logic that combines:
1. Filename-based page number extraction (primary)
2. OCR-based page number detection (fallback when filename doesn't have page numbers)
3. File count-based detection (last resort)
"""

import logging
from typing import Dict, List, Optional, Tuple

from .models import MissingPageResult, FileMetadata
from .missing_page_detector import MissingPageDetector
from .ocr import detect_page_number_via_ocr, is_tesseract_available

logger = logging.getLogger(__name__)


class AutoMissingPageDetector:
    """Automatic missing page detector with multiple detection strategies."""

    def __init__(self, expected_pages_config: Optional[Dict[str, int]] = None):
        """Initialize the auto detector.

        Args:
            expected_pages_config: Dict mapping chart_id to expected page count.
        """
        self.expected_pages_config = expected_pages_config or {}
        self.base_detector = MissingPageDetector(expected_pages_config)
        self._ocr_available = is_tesseract_available()

    def set_expected_pages(self, config: Dict[str, int]) -> None:
        """Update expected pages configuration."""
        self.expected_pages_config = config
        self.base_detector.set_expected_pages(config)

    def detect(
        self, chart_id: str, actual_files: List[FileMetadata], expected_count: int
    ) -> MissingPageResult:
        """Automatically detect missing pages using the best available strategy.

        Priority:
        1. Filename-based page numbers (if most files have page numbers in names)
        2. OCR-based page numbers (if tesseract is available and filenames don't have page numbers)
        3. File count only (count difference, no specific page identification)

        Args:
            chart_id: The chart ID to check.
            actual_files: List of actual file metadata.
            expected_count: Expected number of pages.

        Returns:
            MissingPageResult with missing page information.
        """
        # Strategy 1: Try filename-based detection first
        filename_result = self._detect_via_filename(chart_id, expected_count, actual_files)

        if filename_result.has_page_numbers and len(filename_result.missing_pages) > 0:
            logger.debug("Using filename-based detection for %s", chart_id)
            return filename_result

        # Strategy 2: Try OCR if filename detection didn't find page numbers
        if self._ocr_available:
            ocr_result = self._detect_via_ocr(chart_id, expected_count, actual_files)
            if ocr_result.has_page_numbers:
                logger.debug("Using OCR-based detection for %s", chart_id)
                return ocr_result

        # Strategy 3: Fall back to count-based detection
        logger.debug("Using count-based detection for %s", chart_id)
        return self._detect_via_count(chart_id, expected_count, actual_files)

    def _detect_via_filename(
        self, chart_id: str, expected_count: int, actual_files: List[FileMetadata]
    ) -> MissingPageResult:
        """Detect missing pages using page numbers from filenames."""
        files_with_pages: List[Tuple[int, FileMetadata]] = []

        for f in actual_files:
            page_num = MissingPageDetector.extract_page_number(str(f.path.name))
            if page_num is not None:
                files_with_pages.append((page_num, f))

        has_page_numbers = len(actual_files) > 0 and len(files_with_pages) >= len(actual_files) * 0.5
        actual_count = len(actual_files)
        missing_pages: List[int] = []

        if has_page_numbers and len(files_with_pages) == actual_count:
            expected_set = set(range(1, expected_count + 1))
            actual_set = set(pn for pn, _ in files_with_pages)
            missing_pages = sorted(expected_set - actual_set)
        elif actual_count < expected_count:
            missing_pages = list(range(actual_count + 1, expected_count + 1))

        return MissingPageResult(
            chart_id=chart_id,
            expected_count=expected_count,
            actual_count=actual_count,
            missing_pages=missing_pages,
            has_page_numbers=has_page_numbers and len(files_with_pages) == actual_count,
        )

    def _detect_via_ocr(
        self, chart_id: str, expected_count: int, actual_files: List[FileMetadata]
    ) -> MissingPageResult:
        """Detect missing pages using OCR on images without filename page numbers."""
        files_with_pages: List[Tuple[int, FileMetadata]] = []

        for f in actual_files:
            # First check if filename has page number
            page_num = MissingPageDetector.extract_page_number(str(f.path.name))
            if page_num is not None:
                files_with_pages.append((page_num, f))
            else:
                # Try OCR
                ocr_page = detect_page_number_via_ocr(str(f.path))
                if ocr_page is not None:
                    files_with_pages.append((ocr_page, f))

        has_page_numbers = len(actual_files) > 0 and len(files_with_pages) >= len(actual_files) * 0.5
        actual_count = len(actual_files)
        missing_pages: List[int] = []

        if has_page_numbers and len(files_with_pages) == actual_count:
            expected_set = set(range(1, expected_count + 1))
            actual_set = set(pn for pn, _ in files_with_pages)
            missing_pages = sorted(expected_set - actual_set)

            return MissingPageResult(
                chart_id=chart_id,
                expected_count=expected_count,
                actual_count=actual_count,
                missing_pages=missing_pages,
                has_page_numbers=True,
            )

        return MissingPageResult(
            chart_id=chart_id,
            expected_count=expected_count,
            actual_count=actual_count,
            missing_pages=missing_pages,
            has_page_numbers=False,
        )

    def _detect_via_count(
        self, chart_id: str, expected_count: int, actual_files: List[FileMetadata]
    ) -> MissingPageResult:
        """Detect missing pages using just file count."""
        return self.base_detector.detect_missing_by_count(
            chart_id, expected_count, actual_files
        )

    @property
    def ocr_available(self) -> bool:
        """Check if OCR is available."""
        return self._ocr_available


def auto_detect_missing_pages(
    chart_id: str,
    actual_files: List[FileMetadata],
    expected_config: Dict[str, int],
) -> MissingPageResult:
    """Standalone function for automatic missing page detection.

    Args:
        chart_id: The chart ID to check.
        actual_files: List of actual file metadata.
        expected_config: Dict mapping chart_id to expected page count.

    Returns:
        MissingPageResult with missing page information.
    """
    if chart_id not in expected_config:
        raise KeyError(f"Chart ID '{chart_id}' not found in expected config")

    expected_count = expected_config[chart_id]
    detector = AutoMissingPageDetector(expected_config)
    return detector.detect(chart_id, actual_files, expected_count)