"""Pytest configuration and shared fixtures."""

import pytest
import sys
from pathlib import Path

# Add src to path so tests can import the module
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))


@pytest.fixture
def sample_image_dir(tmp_path):
    """Create a temporary directory with sample image files."""
    chart_dir = tmp_path / "charts"
    chart_dir.mkdir()

    # Create sample chart files
    (chart_dir / "CHART001_001.tif").write_bytes(b'\x00' * 100)
    (chart_dir / "CHART001_002.tif").write_bytes(b'\x00' * 100)
    (chart_dir / "CHART002_001.tif").write_bytes(b'\x00' * 100)

    return chart_dir


@pytest.fixture
def corrupt_image_file(tmp_path):
    """Create a corrupt image file."""
    corrupt_file = tmp_path / "corrupt.tif"
    corrupt_file.write_bytes(b'\xFF\xD8\xFF\xE0\x00\x10JFIF')  # JPEG header but truncated
    return corrupt_file