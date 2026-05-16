"""DataScanner module - scans directories for chart image files."""

import zipfile
import tarfile
from pathlib import Path
from typing import List, Iterator, Optional, Tuple, Dict
from datetime import datetime
import re

from .models import FileMetadata, ChartFiles, ScanResult


# Supported image extensions
IMAGE_EXTENSIONS = {'.tif', '.tiff', '.png', '.jpg', '.jpeg'}
ARCHIVE_EXTENSIONS = {'.zip', '.tar', '.gz', '.tar.gz', '.tgz'}

# Memory optimization: process files in batches to avoid loading all paths at once
_LARGE_DIR_BATCH_SIZE = 100


def is_image_file(path: Path) -> bool:
    """Check if a file is a supported image type."""
    return path.suffix.lower() in IMAGE_EXTENSIONS


def is_archive_file(path: Path) -> bool:
    """Check if a file is a supported archive type."""
    ext = path.suffix.lower()
    name = path.name.lower()
    if ext in {'.zip', '.tar'}:
        return True
    if ext == '.gz' and name.endswith('.tar.gz'):
        return True
    if ext == '.gz' or ext == '.tgz':
        return name.endswith('.tar.gz') or name.endswith('.tgz')
    return False


def scan_directory(
    root_path: str,
    recursive: bool = True,
    include_archives: bool = True
) -> List[Path]:
    """
    Scan a directory for image files.

    Args:
        root_path: Root directory to scan
        recursive: Whether to scan subdirectories
        include_archives: Whether to extract and scan archive contents

    Returns:
        List of Path objects for all discovered image files
    """
    root = Path(root_path)
    if not root.exists():
        raise FileNotFoundError(f"Directory not found: {root_path}")

    results = []

    if recursive:
        for item in _scan_recursive(root, include_archives):
            results.append(item)
    else:
        for item in root.iterdir():
            if item.is_file():
                if is_image_file(item):
                    results.append(item)
                elif include_archives and is_archive_file(item):
                    results.extend(_extract_archive_images(item))

    return results


def _scan_recursive(root: Path, include_archives: bool) -> Iterator[Path]:
    """Recursively scan directory tree."""
    for item in root.rglob('*'):
        if item.is_file():
            if is_image_file(item):
                yield item
            elif include_archives and is_archive_file(item):
                yield from _extract_archive_images(item)


def _extract_archive_images(archive_path: Path) -> Iterator[Path]:
    """Extract archive and yield image paths."""
    try:
        if archive_path.suffix == '.zip':
            with zipfile.ZipFile(archive_path, 'r') as zf:
                for name in zf.namelist():
                    if any(name.lower().endswith(ext) for ext in IMAGE_EXTENSIONS):
                        # Extract to temp location
                        extracted = _extract_single_from_zip(zf, name, archive_path.stem)
                        if extracted:
                            yield extracted
        elif archive_path.name.endswith('.tar.gz') or archive_path.name.endswith('.tgz'):
            with tarfile.open(archive_path, 'r:gz') as tf:
                for member in tf.getmembers():
                    if member.isfile() and any(member.name.lower().endswith(ext) for ext in IMAGE_EXTENSIONS):
                        extracted = _extract_single_from_tar(tf, member, archive_path.stem)
                        if extracted:
                            yield extracted
        elif archive_path.suffix == '.tar':
            with tarfile.open(archive_path, 'r') as tf:
                for member in tf.getmembers():
                    if member.isfile() and any(member.name.lower().endswith(ext) for ext in IMAGE_EXTENSIONS):
                        extracted = _extract_single_from_tar(tf, member, archive_path.stem)
                        if extracted:
                            yield extracted
    except Exception:
        # Skip archives that can't be read
        pass


def _extract_single_from_zip(zf: zipfile.ZipFile, name: str, archive_stem: str) -> Optional[Path]:
    """Extract a single file from zip archive."""
    import tempfile
    try:
        member = zf.getinfo(name)
        if member.file_size > 50 * 1024 * 1024:  # Skip files > 50MB
            return None

        with tempfile.TemporaryDirectory() as tmpdir:
            zf.extract(name, tmpdir)
            extracted = Path(tmpdir) / name
            # Move to a more permanent temp location with proper extension
            dest = Path(tmpdir) / f"{archive_stem}_{Path(name).name}"
            import shutil
            shutil.copy2(extracted, dest)
            return dest
    except Exception:
        return None


def _extract_single_from_tar(tf: tarfile.TarFile, member: tarfile.TarInfo, archive_stem: str) -> Optional[Path]:
    """Extract a single file from tar archive."""
    import tempfile
    try:
        if member.size > 50 * 1024 * 1024:  # Skip files > 50MB
            return None

        with tempfile.TemporaryDirectory() as tmpdir:
            tf.extract(member, tmpdir)
            extracted = Path(tmpdir) / member.name
            dest = Path(tmpdir) / f"{archive_stem}_{Path(member.name).name}"
            import shutil
            shutil.copy2(extracted, dest)
            return dest
    except Exception:
        return None


def get_file_metadata(file_path: Path) -> FileMetadata:
    """Extract metadata from a file path."""
    stat = file_path.stat()
    return FileMetadata(
        path=file_path,
        size=stat.st_size,
        modified_time=datetime.fromtimestamp(stat.st_mtime)
    )


def scan_and_group(
    root_path: str,
    recursive: bool = True,
    include_archives: bool = True
) -> ScanResult:
    """
    Scan directory and group files by chart ID.

    Returns:
        ScanResult with all discovered files grouped by chart
    """
    paths = scan_directory(root_path, recursive, include_archives)

    charts: dict[str, ChartFiles] = {}
    errors = []

    for path in paths:
        try:
            metadata = get_file_metadata(path)
            chart_id, page_number = parse_chart_id_from_filename(path.name)

            if chart_id not in charts:
                charts[chart_id] = ChartFiles(chart_id=chart_id)

            metadata.chart_id = chart_id
            metadata.page_number = page_number
            charts[chart_id].files.append(metadata)
        except Exception as e:
            errors.append(f"Error processing {path}: {e}")

    return ScanResult(
        total_files=len(paths),
        total_charts=len(charts),
        charts=charts,
        errors=errors
    )


def parse_chart_id_from_filename(filename: str) -> Tuple[Optional[str], Optional[int]]:
    """
    Parse chart ID and page number from filename.

    Supports multiple formats:
    - CHART001_001.tif (chart_id_page)
    - CHART001-001.tif
    - CHART001_page001.tif
    - CHART001p001.tif
    - 001_001.tif (page only, no chart ID)
    - CHART001.tif (no page number)

    Returns:
        Tuple of (chart_id, page_number) - either may be None
    """
    stem = Path(filename).stem

    # Try various patterns to extract chart_id and page_number
    patterns = [
        # CHART001_001.tif -> chart_id=CHART001, page=1
        (r'^([A-Za-z0-9]+)[_-](\d+)$', ('chart_id', 'page')),
        # CHART001_page001.tif -> chart_id=CHART001, page=1
        (r'^([A-Za-z0-9]+)[_-]?page(\d+)$', ('chart_id', 'page')),
        # CHART001p001.tif -> chart_id=CHART001, page=1
        (r'^([A-Za-z0-9]+)p(\d+)$', ('chart_id', 'page')),
        # 001_001.tif -> chart_id=None, page=1 (when no prefix chars)
        (r'^(\d+)[_-](\d+)$', ('page', 'page')),
    ]

    for pattern, types in patterns:
        match = re.match(pattern, stem, re.IGNORECASE)
        if match:
            groups = match.groups()
            if types[0] == 'chart_id' and types[1] == 'page':
                return groups[0], int(groups[1])
            else:
                # Just page number, no chart ID
                return None, int(groups[0])

    # Try to find chart ID prefix (letters followed by numbers)
    prefix_match = re.match(r'^([A-Za-z]+)(\d+)(?:[_-]?)(.*)$', stem, re.IGNORECASE)
    if prefix_match:
        chart_id = prefix_match.group(1) + prefix_match.group(2)
        remaining = prefix_match.group(3)
        if remaining:
            page_match = re.match(r'^(\d+)$', remaining)
            if page_match:
                return chart_id, int(page_match)
        return chart_id, None

    # No parseable format found
    return None, None


def group_files_by_chart_id(files: List[FileMetadata]) -> Dict[str, ChartFiles]:
    """Group a list of files by their chart ID."""
    charts: Dict[str, ChartFiles] = {}

    for file_meta in files:
        chart_id = file_meta.chart_id or str(file_meta.path.parent.name)

        if chart_id not in charts:
            charts[chart_id] = ChartFiles(chart_id=chart_id)

        charts[chart_id].files.append(file_meta)

    return charts


def sort_files_by_page(files: List[FileMetadata]) -> List[FileMetadata]:
    """Sort files by page number, then by filename."""
    return sorted(files, key=lambda f: (f.page_number or 0, str(f.path)))


def scan_and_group_lazy(
    root_path: str,
    recursive: bool = True,
    include_archives: bool = True
) -> Iterator[Tuple[str, ChartFiles]]:
    """
    Lazily scan directory and yield chart groups one at a time.
    Memory optimized for large directories (>1000 charts).

    Args:
        root_path: Root directory to scan
        recursive: Whether to scan subdirectories
        include_archives: Whether to extract and scan archive contents

    Yields:
        Tuple of (chart_id, ChartFiles) as they are discovered
    """
    root = Path(root_path)
    if not root.exists():
        raise FileNotFoundError(f"Directory not found: {root_path}")

    # Temporary storage for chart files
    chart_files_temp: Dict[str, List[FileMetadata]] = {}

    # Use generator to avoid loading all paths at once
    if recursive:
        path_iterator = _scan_recursive(root, include_archives)
    else:
        # Non-recursive mode
        def iter_files():
            for item in root.iterdir():
                if item.is_file():
                    if is_image_file(item):
                        yield item
                    elif include_archives and is_archive_file(item):
                        yield from _extract_archive_images(item)
        path_iterator = iter_files()

    for path in path_iterator:
        try:
            metadata = get_file_metadata(path)
            chart_id, page_number = parse_chart_id_from_filename(path.name)

            metadata.chart_id = chart_id
            metadata.page_number = page_number

            if chart_id not in chart_files_temp:
                chart_files_temp[chart_id] = []
            chart_files_temp[chart_id].append(metadata)
        except Exception:
            pass

    # Yield all complete chart groups
    for chart_id, files in chart_files_temp.items():
        yield chart_id, ChartFiles(chart_id=chart_id, files=files)