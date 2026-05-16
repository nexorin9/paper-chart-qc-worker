"""Data models for Paper Chart QC Worker."""

from dataclasses import dataclass, field
from typing import List, Optional, Dict
from pathlib import Path
from datetime import datetime


@dataclass
class FileMetadata:
    """Metadata for a single file."""
    path: Path
    size: int
    modified_time: datetime
    chart_id: Optional[str] = None
    page_number: Optional[int] = None


@dataclass
class ChartFiles:
    """Collection of files belonging to a single chart."""
    chart_id: str
    files: List[FileMetadata] = field(default_factory=list)
    integrity_ok: bool = True
    error_message: Optional[str] = None

    def sorted_files(self) -> List[FileMetadata]:
        """Return files sorted by page number or filename."""
        return sorted(self.files, key=lambda f: (f.page_number or 0, str(f.path)))


@dataclass
class ScanResult:
    """Result of scanning a directory."""
    total_files: int
    total_charts: int
    charts: Dict[str, ChartFiles]
    errors: List[str] = field(default_factory=list)


@dataclass
class MissingPageResult:
    """Result of missing page detection."""
    chart_id: str
    expected_count: int
    actual_count: int
    missing_pages: List[int] = field(default_factory=list)
    has_page_numbers: bool = False

    @property
    def is_missing(self) -> bool:
        return len(self.missing_pages) > 0


@dataclass
class QualityIssue:
    """A quality issue detected in a file."""
    path: Path
    issue_type: str  # 'blur', 'tamper', 'corrupt'
    severity: str  # 'low', 'medium', 'high'
    value: float = 0.0
    message: str = ""


@dataclass
class ChartQualityResult:
    """Quality detection result for a single chart."""
    chart_id: str
    blurry_pages: List[int] = field(default_factory=list)
    tamper_flags: List[int] = field(default_factory=list)
    corrupt_files: List[str] = field(default_factory=list)
    issues: List[QualityIssue] = field(default_factory=list)

    @property
    def total_issues(self) -> int:
        return len(self.issues)