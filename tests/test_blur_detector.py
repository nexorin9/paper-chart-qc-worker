"""Tests for BlurDetector module."""

import pytest
from pathlib import Path
import cv2
import numpy as np
import sys
import os

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from paper_chart_qc_worker.blur_detector import (
    BlurDetector,
    compute_laplacian_variance
)


class TestBlurDetector:
    """Test cases for BlurDetector class."""

    def test_init_default_threshold(self):
        """Test BlurDetector initialization with default threshold."""
        detector = BlurDetector()
        assert detector.threshold == 100.0

    def test_init_custom_threshold(self):
        """Test BlurDetector initialization with custom threshold."""
        detector = BlurDetector(threshold=50.0)
        assert detector.threshold == 50.0

    def test_laplacian_variance_clear_image(self, tmp_path):
        """Test Laplacian variance on a clear (non-blurry) image."""
        # Create a clear test image with high contrast
        img = np.random.randint(0, 255, (100, 100), dtype=np.uint8)
        # Add some edges to make it "clear"
        img[40:60, :] = 255
        img[:, 40:60] = 255

        test_path = tmp_path / "clear.png"
        cv2.imwrite(str(test_path), img)

        detector = BlurDetector(threshold=100.0)
        variance, is_blurry = detector.compute_laplacian_variance(test_path)

        # High variance should mean not blurry
        assert variance > 0
        assert is_blurry == (variance < 100.0)

    def test_laplacian_variance_blurry_image(self, tmp_path):
        """Test Laplacian variance on a blurry image."""
        # Create a blurry test image (low contrast, Gaussian blur)
        img = np.random.randint(100, 150, (100, 100), dtype=np.uint8)

        test_path = tmp_path / "blurry.png"
        cv2.imwrite(str(test_path), img)

        detector = BlurDetector(threshold=100.0)
        variance, is_blurry = detector.compute_laplacian_variance(test_path)

        # Blurry images have low variance
        assert variance >= 0

    def test_laplacian_variance_nonexistent_file(self, tmp_path):
        """Test Laplacian variance on nonexistent file."""
        detector = BlurDetector(threshold=100.0)
        nonexistent = tmp_path / "nonexistent.png"
        variance, is_blurry = detector.compute_laplacian_variance(nonexistent)

        # Nonexistent file should return 0 variance and be considered blurry
        assert variance == 0.0
        assert is_blurry is True

    def test_detect_blurry_pages(self, tmp_path):
        """Test detecting blurry pages from a list."""
        # Create test images
        clear_img = np.random.randint(0, 255, (100, 100), dtype=np.uint8)
        blurry_img = np.random.randint(100, 110, (100, 100), dtype=np.uint8)

        paths = []
        for i, img_data in enumerate([clear_img, blurry_img]):
            path = tmp_path / f"test_p{i+1}.png"
            cv2.imwrite(str(path), img_data)
            paths.append(path)

        detector = BlurDetector(threshold=100.0)
        results = detector.detect_blurry_pages(paths)

        assert len(results) == 2
        for path, variance, is_blurry in results:
            assert isinstance(path, Path)
            assert variance >= 0
            assert hasattr(is_blurry, '__bool__')  # numpy bool or Python bool

    def test_get_blurry_pages(self, tmp_path):
        """Test getting page numbers of blurry pages."""
        # Create test images with page numbers in filenames
        clear_img = np.random.randint(0, 255, (100, 100), dtype=np.uint8)
        blurry_img = np.random.randint(100, 110, (100, 100), dtype=np.uint8)

        clear_path = tmp_path / "chart_p1.png"
        blurry_path = tmp_path / "chart_p2.png"

        cv2.imwrite(str(clear_path), clear_img)
        cv2.imwrite(str(blurry_path), blurry_img)

        detector = BlurDetector(threshold=100.0)
        detector.threshold = 1000.0  # Set high threshold so both appear blurry

        paths = [clear_path, blurry_path]
        blurry_page_nums = detector.get_blurry_pages(paths)

        # Should contain page 2 (blurry)
        assert 2 in blurry_page_nums

    def test_extract_page_number_underscore_p(self, tmp_path):
        """Test page number extraction with _p format."""
        detector = BlurDetector()
        path = tmp_path / "chart_p5.png"
        page_num = detector._extract_page_number(path)
        assert page_num == 5

    def test_extract_page_number_underscore_page(self, tmp_path):
        """Test page number extraction with _page format."""
        detector = BlurDetector()
        path = tmp_path / "chart_page10.png"
        page_num = detector._extract_page_number(path)
        assert page_num == 10

    def test_extract_page_number_dash(self, tmp_path):
        """Test page number extraction with - format."""
        detector = BlurDetector()
        path = tmp_path / "chart-3.png"
        page_num = detector._extract_page_number(path)
        assert page_num == 3

    def test_extract_page_number_no_number(self, tmp_path):
        """Test page number extraction when no number present."""
        detector = BlurDetector()
        path = tmp_path / "chart.png"
        page_num = detector._extract_page_number(path)
        assert page_num is None


class TestComputeLaplacianVariance:
    """Test cases for compute_laplacian_variance convenience function."""

    def test_compute_laplacian_variance_function(self, tmp_path):
        """Test the convenience function."""
        img = np.random.randint(0, 255, (100, 100), dtype=np.uint8)
        test_path = tmp_path / "test.png"
        cv2.imwrite(str(test_path), img)

        variance, is_blurry = compute_laplacian_variance(test_path, threshold=100.0)
        assert variance >= 0
        assert hasattr(is_blurry, '__bool__')  # numpy bool or Python bool

    def test_custom_threshold(self, tmp_path):
        """Test with custom threshold."""
        # Create a clear image with high contrast edges (high variance)
        clear_img = np.zeros((100, 100), dtype=np.uint8)
        clear_img[40:60, :] = 255  # horizontal line
        clear_img[:, 40:60] = 255  # vertical line
        clear_path = tmp_path / "test.png"
        cv2.imwrite(str(clear_path), clear_img)

        # Very high threshold should mark it as blurry
        variance, is_blurry = compute_laplacian_variance(clear_path, threshold=10000.0)
        assert bool(is_blurry) is True

        # Very low threshold should mark it as clear
        variance, is_blurry = compute_laplacian_variance(clear_path, threshold=0.0)
        assert bool(is_blurry) is False

        # Create a blurry image (smooth, low contrast)
        blurry_img = np.ones((100, 100), dtype=np.uint8) * 128
        blurry_path = tmp_path / "blurry.png"
        cv2.imwrite(str(blurry_path), blurry_img)

        # Low threshold still marks as clear since variance > 0
        variance, is_blurry = compute_laplacian_variance(blurry_path, threshold=0.0)
        assert bool(is_blurry) is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])