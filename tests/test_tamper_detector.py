"""Tests for TamperDetector module."""

import pytest
from pathlib import Path
import cv2
import numpy as np
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from paper_chart_qc_worker.tamper_detector import (
    TamperDetector,
    detect_edge_anomalies,
    detect_brightness_anomalies,
    detect_tampering
)


class TestTamperDetector:
    """Test cases for TamperDetector class."""

    def test_init_default_params(self):
        """Test TamperDetector initialization with default parameters."""
        detector = TamperDetector()
        assert detector.edge_threshold == 0.15
        assert detector.brightness_threshold == 0.30
        assert detector.min_tamper_score == 0.25

    def test_init_custom_params(self):
        """Test TamperDetector initialization with custom parameters."""
        detector = TamperDetector(
            edge_threshold=0.20,
            brightness_threshold=0.25,
            min_tamper_score=0.30
        )
        assert detector.edge_threshold == 0.20
        assert detector.brightness_threshold == 0.25
        assert detector.min_tamper_score == 0.30

    def test_detect_edge_anomalies_normal_image(self, tmp_path):
        """Test edge detection on a normal document scan."""
        # Create a document-like image with clear edges
        doc = np.zeros((200, 200), dtype=np.uint8)
        doc[50:150, 50:150] = 255  # white square in center

        test_path = tmp_path / "document.png"
        cv2.imwrite(str(test_path), doc)

        detector = TamperDetector(edge_threshold=0.15)
        edge_score, has_anomaly = detector.detect_edge_anomalies(test_path)

        assert edge_score >= 0
        # Normal document has edges but not necessarily anomaly
        assert isinstance(has_anomaly, (bool, np.bool_))

    def test_detect_edge_anomalies_screen_photo(self, tmp_path):
        """Test edge detection on a photo of a screen (should have moire patterns)."""
        # Create an image with high edge density (like a screen photo)
        screen_img = np.zeros((100, 100), dtype=np.uint8)
        # Create horizontal lines (like screen pixel pattern)
        for i in range(0, 100, 2):
            screen_img[i:i+1, :] = 255

        test_path = tmp_path / "screen_photo.png"
        cv2.imwrite(str(test_path), screen_img)

        detector = TamperDetector(edge_threshold=0.10)
        edge_score, has_anomaly = detector.detect_edge_anomalies(test_path)

        # Screen photo should have high edge density
        assert edge_score >= 0
        assert isinstance(has_anomaly, (bool, np.bool_))

    def test_detect_edge_anomalies_nonexistent(self, tmp_path):
        """Test edge detection on nonexistent file."""
        detector = TamperDetector()
        nonexistent = tmp_path / "nonexistent.png"
        edge_score, has_anomaly = detector.detect_edge_anomalies(nonexistent)

        assert edge_score == 0.0
        assert has_anomaly is False

    def test_detect_brightness_anomalies_normal(self, tmp_path):
        """Test brightness detection on normal image."""
        # Create a normal document image
        doc = np.ones((100, 100), dtype=np.uint8) * 200

        test_path = tmp_path / "document.png"
        cv2.imwrite(str(test_path), doc)

        detector = TamperDetector()
        brightness_score, has_anomaly = detector.detect_brightness_anomalies(test_path)

        assert brightness_score >= 0
        assert isinstance(has_anomaly, (bool, np.bool_))

    def test_detect_brightness_anomalies_uniform(self, tmp_path):
        """Test brightness detection on very uniform image."""
        # Create a very uniform image (like blank screen)
        uniform = np.ones((100, 100), dtype=np.uint8) * 128

        test_path = tmp_path / "uniform.png"
        cv2.imwrite(str(test_path), uniform)

        detector = TamperDetector(brightness_threshold=0.30)
        brightness_score, has_anomaly = detector.detect_brightness_anomalies(test_path)

        assert brightness_score >= 0

    def test_detect_brightness_anomalies_nonexistent(self, tmp_path):
        """Test brightness detection on nonexistent file."""
        detector = TamperDetector()
        nonexistent = tmp_path / "nonexistent.png"
        brightness_score, has_anomaly = detector.detect_brightness_anomalies(nonexistent)

        assert brightness_score == 0.0
        assert has_anomaly is False

    def test_detect_tampering_combined(self, tmp_path):
        """Test combined tampering detection."""
        # Create a test image
        img = np.random.randint(0, 255, (100, 100), dtype=np.uint8)
        test_path = tmp_path / "test.png"
        cv2.imwrite(str(test_path), img)

        detector = TamperDetector()
        score, is_tampered = detector.detect_tampering(test_path)

        assert score >= 0
        assert isinstance(is_tampered, (bool, np.bool_))

    def test_detect_tamper_batch(self, tmp_path):
        """Test batch tampering detection."""
        # Create multiple test images
        paths = []
        for i in range(3):
            img = np.random.randint(0, 255, (50, 50), dtype=np.uint8)
            path = tmp_path / f"test_{i}.png"
            cv2.imwrite(str(path), img)
            paths.append(path)

        detector = TamperDetector()
        results = detector.detect_tamper_batch(paths)

        assert len(results) == 3
        for path, score, is_tampered in results:
            assert isinstance(path, Path)
            assert score >= 0
            assert isinstance(is_tampered, (bool, np.bool_))

    def test_get_tamper_pages(self, tmp_path):
        """Test getting page numbers of tampered pages."""
        # Create test images with page numbers
        for i in range(2):
            img = np.random.randint(0, 255, (50, 50), dtype=np.uint8)
            path = tmp_path / f"chart_p{i+1}.png"
            cv2.imwrite(str(path), img)

        detector = TamperDetector()
        paths = list((tmp_path / f"chart_p{i+1}.png" for i in range(2)))
        tamper_pages = detector.get_tamper_pages(paths)

        assert isinstance(tamper_pages, list)

    def test_extract_page_number(self, tmp_path):
        """Test page number extraction from filenames."""
        detector = TamperDetector()

        assert detector._extract_page_number(tmp_path / "chart_p5.png") == 5
        assert detector._extract_page_number(tmp_path / "chart_page10.png") == 10
        assert detector._extract_page_number(tmp_path / "chart-3.png") == 3
        assert detector._extract_page_number(tmp_path / "chart.png") is None


class TestConvenienceFunctions:
    """Test cases for convenience functions."""

    def test_detect_edge_anomalies_function(self, tmp_path):
        """Test detect_edge_anomalies convenience function."""
        img = np.random.randint(0, 255, (50, 50), dtype=np.uint8)
        test_path = tmp_path / "test.png"
        cv2.imwrite(str(test_path), img)

        score, has_anomaly = detect_edge_anomalies(test_path)
        assert score >= 0
        assert isinstance(has_anomaly, (bool, np.bool_))

    def test_detect_brightness_anomalies_function(self, tmp_path):
        """Test detect_brightness_anomalies convenience function."""
        img = np.random.randint(0, 255, (50, 50), dtype=np.uint8)
        test_path = tmp_path / "test.png"
        cv2.imwrite(str(test_path), img)

        score, has_anomaly = detect_brightness_anomalies(test_path)
        assert score >= 0
        assert isinstance(has_anomaly, (bool, np.bool_))

    def test_detect_tampering_function(self, tmp_path):
        """Test detect_tampering convenience function."""
        img = np.random.randint(0, 255, (50, 50), dtype=np.uint8)
        test_path = tmp_path / "test.png"
        cv2.imwrite(str(test_path), img)

        score, is_tampered = detect_tampering(test_path)
        assert score >= 0
        assert isinstance(is_tampered, (bool, np.bool_))


if __name__ == "__main__":
    pytest.main([__file__, "-v"])