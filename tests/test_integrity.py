"""Tests for integrity checker module."""

import pytest
from pathlib import Path
from PIL import Image
import tempfile
import os

from paper_chart_qc_worker.integrity_checker import (
    verify_image_integrity,
    verify_images_batch,
    get_corrupted_files,
    get_valid_files,
    IntegrityCheckResult
)


@pytest.fixture
def temp_image_file():
    """Create a temporary valid image file."""
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
        img = Image.new('RGB', (100, 100), color='red')
        img.save(f, 'PNG')
        temp_path = Path(f.name)

    yield temp_path

    # Cleanup
    if temp_path.exists():
        os.unlink(temp_path)


@pytest.fixture
def temp_corrupted_file():
    """Create a temporary corrupted file."""
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
        f.write(b'not a valid image file content')
        f.flush()
        temp_path = Path(f.name)

    yield temp_path

    # Cleanup
    if temp_path.exists():
        os.unlink(temp_path)


@pytest.fixture
def temp_jpeg_file():
    """Create a temporary JPEG file."""
    with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as f:
        img = Image.new('RGB', (200, 150), color='blue')
        img.save(f, 'JPEG')
        temp_path = Path(f.name)

    yield temp_path

    # Cleanup
    if temp_path.exists():
        os.unlink(temp_path)


class TestVerifyImageIntegrity:
    """Test verify_image_integrity function."""

    def test_valid_png_image(self, temp_image_file):
        """Test verification of valid PNG image."""
        result = verify_image_integrity(temp_image_file)

        assert result.is_valid is True
        assert result.error is None
        assert result.width == 100
        assert result.height == 100
        assert result.format == 'PNG'

    def test_valid_jpeg_image(self, temp_jpeg_file):
        """Test verification of valid JPEG image."""
        result = verify_image_integrity(temp_jpeg_file)

        assert result.is_valid is True
        assert result.error is None
        assert result.width == 200
        assert result.height == 150
        assert result.format == 'JPEG'

    def test_corrupted_image_file(self, temp_corrupted_file):
        """Test verification of corrupted image file."""
        result = verify_image_integrity(temp_corrupted_file)

        assert result.is_valid is False
        assert result.error is not None

    def test_nonexistent_file(self):
        """Test verification of non-existent file."""
        result = verify_image_integrity(Path('/nonexistent/path/image.png'))

        assert result.is_valid is False
        assert result.error is not None

    def test_result_repr_valid(self, temp_image_file):
        """Test __repr__ for valid result."""
        result = verify_image_integrity(temp_image_file)
        repr_str = repr(result)

        assert 'valid' in repr_str
        assert '100x100' in repr_str

    def test_result_repr_invalid(self, temp_corrupted_file):
        """Test __repr__ for invalid result."""
        result = verify_image_integrity(temp_corrupted_file)
        repr_str = repr(result)

        assert 'invalid' in repr_str
        assert 'error=' in repr_str


class TestVerifyImagesBatch:
    """Test verify_images_batch function."""

    def test_batch_valid_images(self, temp_image_file, temp_jpeg_file):
        """Test batch verification with valid images."""
        results = verify_images_batch([temp_image_file, temp_jpeg_file])

        assert len(results) == 2
        assert all(r.is_valid for r in results)

    def test_batch_mixed_images(self, temp_image_file, temp_corrupted_file):
        """Test batch verification with mixed valid/corrupted images."""
        results = verify_images_batch([temp_image_file, temp_corrupted_file])

        assert len(results) == 2
        valid_count = sum(1 for r in results if r.is_valid)
        assert valid_count == 1

    def test_batch_empty_list(self):
        """Test batch verification with empty list."""
        results = verify_images_batch([])

        assert len(results) == 0


class TestGetCorruptedFiles:
    """Test get_corrupted_files function."""

    def test_get_corrupted_from_mixed_results(self, temp_image_file, temp_corrupted_file):
        """Test filtering corrupted files from results."""
        results = verify_images_batch([temp_image_file, temp_corrupted_file])
        corrupted = get_corrupted_files(results)

        assert len(corrupted) == 1

    def test_get_corrupted_from_all_valid(self, temp_image_file, temp_jpeg_file):
        """Test filtering when all files are valid."""
        results = verify_images_batch([temp_image_file, temp_jpeg_file])
        corrupted = get_corrupted_files(results)

        assert len(corrupted) == 0

    def test_get_corrupted_empty_results(self):
        """Test filtering from empty results."""
        corrupted = get_corrupted_files([])

        assert len(corrupted) == 0


class TestGetValidFiles:
    """Test get_valid_files function."""

    def test_get_valid_from_mixed_results(self, temp_image_file, temp_corrupted_file):
        """Test filtering valid files from results."""
        results = verify_images_batch([temp_image_file, temp_corrupted_file])
        valid = get_valid_files(results)

        assert len(valid) == 1

    def test_get_valid_from_all_corrupted(self, temp_corrupted_file):
        """Test filtering when all files are corrupted."""
        results = verify_images_batch([temp_corrupted_file])
        valid = get_valid_files(results)

        assert len(valid) == 0

    def test_get_valid_empty_results(self):
        """Test filtering from empty results."""
        valid = get_valid_files([])

        assert len(valid) == 0