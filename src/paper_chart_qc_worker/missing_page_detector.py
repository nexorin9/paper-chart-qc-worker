"""Missing page detection for paper chart quality control."""

from typing import List, Dict, Optional, Tuple
import re

from .models import MissingPageResult, FileMetadata


class MissingPageDetector:
    """Detector for missing pages in chart document scans."""

    def __init__(self, expected_pages_config: Optional[Dict[str, int]] = None):
        """Initialize detector with expected pages configuration.

        Args:
            expected_pages_config: Dict mapping chart_id to expected page count.
        """
        self.expected_pages_config = expected_pages_config or {}

    def set_expected_pages(self, config: Dict[str, int]) -> None:
        """Update expected pages configuration.

        Args:
            config: Dict mapping chart_id to expected page count.
        """
        self.expected_pages_config = config

    def detect_missing_by_count(
        self, chart_id: str, expected_count: int, actual_files: List[FileMetadata]
    ) -> MissingPageResult:
        """Detect missing pages by comparing expected vs actual file count.

        Args:
            chart_id: The chart ID to check.
            expected_count: Expected number of pages.
            actual_files: List of actual file metadata.

        Returns:
            MissingPageResult with missing page information.
        """
        actual_count = len(actual_files)
        missing_pages: List[int] = []

        # Try to extract page numbers from filenames
        files_with_pages: List[Tuple[int, FileMetadata]] = []
        has_page_numbers = False

        for f in actual_files:
            if f.page_number is not None:
                files_with_pages.append((f.page_number, f))
                has_page_numbers = True

        if has_page_numbers and len(files_with_pages) == actual_count:
            # We have page numbers, can identify specific missing pages
            expected_set = set(range(1, expected_count + 1))
            actual_set = set(pn for pn, _ in files_with_pages)
            missing_pages = sorted(expected_set - actual_set)
        else:
            # No page numbers, just report count difference
            if actual_count < expected_count:
                missing_pages = list(range(actual_count + 1, expected_count + 1))

        return MissingPageResult(
            chart_id=chart_id,
            expected_count=expected_count,
            actual_count=actual_count,
            missing_pages=missing_pages,
            has_page_numbers=has_page_numbers,
        )

    def detect_from_config(
        self, chart_id: str, actual_files: List[FileMetadata]
    ) -> MissingPageResult:
        """Detect missing pages using the configured expected count.

        Args:
            chart_id: The chart ID to check.
            actual_files: List of actual file metadata.

        Returns:
            MissingPageResult with missing page information.

        Raises:
            KeyError: If chart_id is not in expected pages config.
        """
        if chart_id not in self.expected_pages_config:
            raise KeyError(f"Chart ID '{chart_id}' not found in expected pages config")

        expected_count = self.expected_pages_config[chart_id]
        return self.detect_missing_by_count(chart_id, expected_count, actual_files)

    def detect_missing_pages(
        self, chart_id: str, actual_files: List[FileMetadata], expected_count: int
    ) -> MissingPageResult:
        """Alias for detect_missing_by_count for backward compatibility.

        Args:
            chart_id: The chart ID to check.
            actual_files: List of actual file metadata.
            expected_count: Expected number of pages.

        Returns:
            MissingPageResult with missing page information.
        """
        return self.detect_missing_by_count(chart_id, expected_count, actual_files)

    @staticmethod
    def extract_page_number(filename: str) -> Optional[int]:
        """Extract page number from filename.

        Supports formats like:
        - chart_001_page_05.tif
        - CHART001_5.png
        - image_3.jpg
        - 003_page_07.tiff

        Args:
            filename: The filename to parse.

        Returns:
            Page number if found, None otherwise.
        """
        # Pattern 1: _page_N or _PAGE_N
        match = re.search(r'[_-]page[_-](\d+)', filename, re.IGNORECASE)
        if match:
            num = int(match.group(1))
            if num > 0:
                return num

        # Pattern 2: page_N at end before extension
        match = re.search(r'[_-]p(\d+)', filename, re.IGNORECASE)
        if match:
            num = int(match.group(1))
            if num > 0:
                return num

        # Pattern 3: numeric suffix after chart ID (e.g., CHART001_5)
        match = re.search(r'[A-Za-z]+(\d+)[_-](\d+)', filename)
        if match:
            num = int(match.group(2))
            if num > 0:
                return num

        # Pattern 4: _NNN at end before extension (e.g., image_03.jpg)
        match = re.search(r'[_-](\d+)\.[A-Za-z]+$', filename)
        if match:
            num = int(match.group(1))
            if num > 0:
                return num

        # Pattern 5: standalone number before extension
        match = re.search(r'[_-](\d{1,4})\.[A-Za-z]+$', filename)
        if match:
            num = int(match.group(1))
            if num > 0 and num <= 9999:
                return num

        return None

    @staticmethod
    def infer_missing_ranges(missing_pages: List[int]) -> List[str]:
        """Convert list of missing page numbers to readable ranges.

        Args:
            missing_pages: List of missing page numbers.

        Returns:
            List of range strings like ["3", "5-7", "10"].
        """
        if not missing_pages:
            return []

        ranges: List[str] = []
        start = missing_pages[0]
        end = missing_pages[0]

        for page in missing_pages[1:]:
            if page == end + 1:
                end = page
            else:
                if start == end:
                    ranges.append(str(start))
                else:
                    ranges.append(f"{start}-{end}")
                start = page
                end = page

        # Handle last range
        if start == end:
            ranges.append(str(start))
        else:
            ranges.append(f"{start}-{end}")

        return ranges


def detect_missing_by_count(
    chart_id: str, expected_count: int, actual_files: List[FileMetadata]
) -> MissingPageResult:
    """Standalone function for missing page detection.

    Args:
        chart_id: The chart ID to check.
        expected_count: Expected number of pages.
        actual_files: List of actual file metadata.

    Returns:
        MissingPageResult with missing page information.
    """
    detector = MissingPageDetector()
    return detector.detect_missing_by_count(chart_id, expected_count, actual_files)